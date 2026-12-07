#!/usr/bin/env python3
"""Deterministic, parent-controlled exposure harness for skimming trials.

The harness accepts a small, already-projected packet.  It deliberately does
not know how to read Bygone manifests or candidate tours.  The packet and the
serialized session state are parent-private; a reviewer should receive only
the response returned by ``ReaderSession`` or the CLI.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from pathlib import Path
from typing import Any, Mapping, Sequence


SCHEMA_VERSION = 1
STATE_VERSION = 1
DEFAULT_BUDGET_SECONDS = Fraction(300)
DEFAULT_WORDS_PER_SECOND = 3
DEFAULT_ACTION_SECONDS = Fraction(5)
DEFAULT_MAX_DISPLAY_WORDS = 120
DEFAULT_LOG_PATH = "/tmp/tour-quality-harness.log"
CUT_MARKER = "[excerpt cut]"
MIN_MAX_DISPLAY_WORDS = 8
INVALID_ACTION_INPUT = "invalid"

PACKET_KEYS = frozenset({"schema_version", "title", "main", "branches", "checks"})
NODE_KEYS = frozenset({"id", "title", "text", "child_ids"})
NODE_COLLECTIONS = ("main", "branches", "checks")
TEXT_SPLIT_RE = re.compile(r"\S+")


class Action(str, Enum):
    """Reviewer actions accepted by the harness."""

    CONTENTS = "contents"
    JUMP = "jump"
    CONTINUE = "continue"
    ENTER = "enter"
    RETURN = "return"
    INSPECT = "inspect"
    FINISH = "finish"


class CliCommand(str, Enum):
    INIT = "init"
    ACT = "act"
    RUN = "run"


class NodeKind(str, Enum):
    MAIN = "main"
    BRANCH = "branch"
    CHECK = "check"


COLLECTION_KINDS = {
    "main": NodeKind.MAIN,
    "branches": NodeKind.BRANCH,
    "checks": NodeKind.CHECK,
}


class ResponseStatus(str, Enum):
    ACTIVE = "active"
    DENIED = "denied"
    TERMINAL = "terminal"


class TerminalReason(str, Enum):
    FINISHED = "finished"
    EXHAUSTED = "exhausted"
    COMPLETED = "completed"


class ViewMode(str, Enum):
    NODE = "node"
    OUTLINE = "outline"


ERROR_REQUEST_DENIED = "request_denied"
ERROR_NOT_STARTED = "session_not_started"
ERROR_NO_RETURN_TARGET = "return_unavailable"
ERROR_NO_CONTINUATION = "continue_unavailable"
ERROR_INVALID_ACTION = "invalid_action"
ERROR_TARGET_NOT_EXPOSED = "target_not_exposed"
ERROR_WRONG_TARGET_KIND = "target_kind_unavailable"

CONTROL_CONTENTS = Action.CONTENTS.value
CONTROL_CONTINUE = Action.CONTINUE.value
CONTROL_RETURN = Action.RETURN.value
CONTROL_FINISH = Action.FINISH.value


class PacketValidationError(ValueError):
    """Raised when a parent packet does not satisfy the wire schema."""


class StateValidationError(ValueError):
    """Raised when a parent-owned serialized state cannot be restored."""


class _DisplayUnavailable(RuntimeError):
    """The remaining simulated budget cannot fit a safe response envelope."""


def _words(value: str) -> tuple[str, ...]:
    return tuple(TEXT_SPLIT_RE.findall(value))


def _word_count(value: str) -> int:
    return len(_words(value))


def _fraction_from_value(value: Any, *, name: str) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric")
    if isinstance(value, Fraction):
        result = value
    elif isinstance(value, int):
        result = Fraction(value)
    elif isinstance(value, float):
        result = Fraction(str(value))
    elif isinstance(value, str):
        try:
            result = Fraction(value)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(f"{name} must be a number") from exc
    else:
        raise ValueError(f"{name} must be numeric")
    if result <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return result


def _fraction_to_wire(value: Fraction) -> int | float:
    if value.denominator == 1:
        return value.numerator
    return float(value)


def _parse_json_no_duplicates(raw: str | bytes) -> Any:
    def pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise PacketValidationError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    try:
        return json.loads(raw, object_pairs_hook=pairs_hook)
    except json.JSONDecodeError as exc:
        raise PacketValidationError(f"invalid JSON packet: {exc.msg}") from exc


@dataclass(frozen=True)
class TrialConfig:
    """Immutable policy values selected only when a session is initialized."""

    budget_seconds: Fraction = DEFAULT_BUDGET_SECONDS
    words_per_second: int = DEFAULT_WORDS_PER_SECOND
    action_seconds: Fraction = DEFAULT_ACTION_SECONDS
    max_display_words: int = DEFAULT_MAX_DISPLAY_WORDS

    def __post_init__(self) -> None:
        budget = _fraction_from_value(self.budget_seconds, name="budget_seconds")
        action = _fraction_from_value(self.action_seconds, name="action_seconds")
        if isinstance(self.words_per_second, bool) or not isinstance(
            self.words_per_second, int
        ):
            raise ValueError("words_per_second must be an integer")
        if self.words_per_second <= 0:
            raise ValueError("words_per_second must be greater than zero")
        if isinstance(self.max_display_words, bool) or not isinstance(
            self.max_display_words, int
        ):
            raise ValueError("max_display_words must be an integer")
        if self.max_display_words < MIN_MAX_DISPLAY_WORDS:
            raise ValueError(
                f"max_display_words must be at least {MIN_MAX_DISPLAY_WORDS}"
            )
        object.__setattr__(self, "budget_seconds", budget)
        object.__setattr__(self, "action_seconds", action)

    def to_state(self) -> dict[str, Any]:
        return {
            "budget_seconds": str(self.budget_seconds),
            "words_per_second": self.words_per_second,
            "action_seconds": str(self.action_seconds),
            "max_display_words": self.max_display_words,
        }

    @classmethod
    def from_state(cls, value: Mapping[str, Any]) -> "TrialConfig":
        expected = {
            "budget_seconds",
            "words_per_second",
            "action_seconds",
            "max_display_words",
        }
        if set(value) != expected:
            raise StateValidationError("invalid serialized trial configuration")
        try:
            return cls(
                budget_seconds=Fraction(str(value["budget_seconds"])),
                words_per_second=value["words_per_second"],
                action_seconds=Fraction(str(value["action_seconds"])),
                max_display_words=value["max_display_words"],
            )
        except (TypeError, ValueError, ZeroDivisionError) as exc:
            raise StateValidationError("invalid serialized trial configuration") from exc


@dataclass(frozen=True)
class ReaderRequest:
    """One reviewer command.  Strings are accepted only at the CLI boundary."""

    action: Action | str
    target_id: str | None = None


@dataclass(frozen=True)
class _FrozenNode:
    id: str
    kind: NodeKind
    title: str
    text: str
    child_ids: tuple[str, ...]
    text_words: tuple[str, ...]


@dataclass(frozen=True)
class _FrozenCandidate:
    schema_version: int
    title: str
    main_ids: tuple[str, ...]
    nodes: tuple[tuple[str, _FrozenNode], ...]

    def node(self, node_id: str) -> _FrozenNode:
        for candidate_id, node in self.nodes:
            if candidate_id == node_id:
                return node
        raise KeyError(node_id)

    def as_mapping(self) -> dict[str, Any]:
        by_kind: dict[NodeKind, list[dict[str, Any]]] = {
            NodeKind.MAIN: [],
            NodeKind.BRANCH: [],
            NodeKind.CHECK: [],
        }
        for _, node in self.nodes:
            by_kind[node.kind].append(
                {
                    "id": node.id,
                    "title": node.title,
                    "text": node.text,
                    "child_ids": list(node.child_ids),
                }
            )
        return {
            "schema_version": self.schema_version,
            "title": self.title,
            "main": [next(item for item in by_kind[NodeKind.MAIN] if item["id"] == node_id) for node_id in self.main_ids],
            "branches": by_kind[NodeKind.BRANCH],
            "checks": by_kind[NodeKind.CHECK],
        }


@dataclass
class _Frame:
    node_id: str
    text_cursor: int = 0
    title_shown: bool = False
    exposed_child_ids: set[str] = field(default_factory=set)

    def to_state(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "text_cursor": self.text_cursor,
            "title_shown": self.title_shown,
            "exposed_child_ids": sorted(self.exposed_child_ids),
        }

    @classmethod
    def from_state(cls, value: Mapping[str, Any]) -> "_Frame":
        expected = {"node_id", "text_cursor", "title_shown", "exposed_child_ids"}
        if set(value) != expected:
            raise StateValidationError("invalid serialized reader frame")
        node_id = value["node_id"]
        text_cursor = value["text_cursor"]
        title_shown = value["title_shown"]
        exposed = value["exposed_child_ids"]
        if (
            not isinstance(node_id, str)
            or isinstance(text_cursor, bool)
            or not isinstance(text_cursor, int)
            or not isinstance(title_shown, bool)
            or not isinstance(exposed, list)
            or any(not isinstance(item, str) for item in exposed)
        ):
            raise StateValidationError("invalid serialized reader frame")
        return cls(node_id, text_cursor, title_shown, set(exposed))


def _ensure_mapping(value: Any, *, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise PacketValidationError(f"{name} must be an object")
    return value


def _ensure_string(value: Any, *, name: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise PacketValidationError(f"{name} must be a non-empty string")
    return value


def _ensure_id(value: Any, *, name: str) -> str:
    result = _ensure_string(value, name=name)
    if any(character.isspace() for character in result):
        raise PacketValidationError(f"{name} must not contain whitespace")
    return result


def _parse_packet(packet: Mapping[str, Any] | str | bytes) -> _FrozenCandidate:
    if isinstance(packet, (str, bytes)):
        packet_value = _parse_json_no_duplicates(packet)
    else:
        packet_value = packet
    packet_mapping = _ensure_mapping(packet_value, name="packet")
    if set(packet_mapping) != PACKET_KEYS:
        raise PacketValidationError("packet has unexpected or missing fields")
    if packet_mapping["schema_version"] != SCHEMA_VERSION:
        raise PacketValidationError("unsupported packet schema_version")
    title = _ensure_string(packet_mapping["title"], name="title")

    parsed: list[tuple[NodeKind, dict[str, Any]]] = []
    for collection_name in NODE_COLLECTIONS:
        collection = packet_mapping[collection_name]
        if not isinstance(collection, list):
            raise PacketValidationError(f"{collection_name} must be an array")
        if collection_name == "main" and not collection:
            raise PacketValidationError("main must not be empty")
        kind = COLLECTION_KINDS[collection_name]
        for index, raw_node in enumerate(collection):
            node_mapping = _ensure_mapping(raw_node, name=f"{collection_name}[{index}]")
            if set(node_mapping) != NODE_KEYS:
                raise PacketValidationError(
                    f"{collection_name}[{index}] has unexpected or missing fields"
                )
            node_id = _ensure_id(node_mapping["id"], name=f"{collection_name}[{index}].id")
            node_title = _ensure_string(
                node_mapping["title"], name=f"{node_id}.title"
            )
            node_text = _ensure_string(
                node_mapping["text"], name=f"{node_id}.text", allow_empty=True
            )
            child_ids_value = node_mapping["child_ids"]
            if not isinstance(child_ids_value, list):
                raise PacketValidationError(f"{node_id}.child_ids must be an array")
            child_ids: list[str] = []
            for child_index, child_id in enumerate(child_ids_value):
                parsed_child_id = _ensure_id(
                    child_id, name=f"{node_id}.child_ids[{child_index}]"
                )
                if parsed_child_id in child_ids:
                    raise PacketValidationError(f"{node_id} repeats a child id")
                child_ids.append(parsed_child_id)
            parsed.append(
                (
                    kind,
                    {
                        "id": node_id,
                        "title": node_title,
                        "text": node_text,
                        "child_ids": tuple(child_ids),
                    },
                )
            )

    ids: dict[str, NodeKind] = {}
    raw_by_id: dict[str, dict[str, Any]] = {}
    for kind, raw_node in parsed:
        node_id = raw_node["id"]
        if node_id in ids:
            raise PacketValidationError(f"duplicate node id: {node_id}")
        ids[node_id] = kind
        raw_by_id[node_id] = raw_node

    main_ids = tuple(raw_node["id"] for kind, raw_node in parsed if kind is NodeKind.MAIN)
    for node_id, raw_node in raw_by_id.items():
        for child_id in raw_node["child_ids"]:
            if child_id not in ids:
                raise PacketValidationError(f"{node_id} names unknown child id")
            if ids[node_id] is NodeKind.MAIN and ids[child_id] is NodeKind.MAIN:
                raise PacketValidationError("main nodes must use the ordered main list")
            if ids[node_id] is not NodeKind.MAIN and ids[child_id] is NodeKind.MAIN:
                raise PacketValidationError("branch/check nodes cannot point to main nodes")

    reachable: set[str] = set()
    visiting: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in visiting:
            raise PacketValidationError("packet node graph must be acyclic")
        if node_id in reachable:
            return
        visiting.add(node_id)
        reachable.add(node_id)
        for child_id in raw_by_id[node_id]["child_ids"]:
            visit(child_id)
        visiting.remove(node_id)

    for main_id in main_ids:
        visit(main_id)
    if reachable != set(ids):
        raise PacketValidationError("every branch/check must be reachable from main")

    nodes: list[tuple[str, _FrozenNode]] = []
    for kind, raw_node in parsed:
        frozen_node = _FrozenNode(
            id=raw_node["id"],
            kind=kind,
            title=raw_node["title"],
            text=raw_node["text"],
            child_ids=raw_node["child_ids"],
            text_words=_words(raw_node["text"]),
        )
        nodes.append((frozen_node.id, frozen_node))

    return _FrozenCandidate(SCHEMA_VERSION, title, main_ids, tuple(nodes))


def _request_action(value: Action | str) -> Action | None:
    if isinstance(value, Action):
        return value
    if isinstance(value, str):
        try:
            return Action(value)
        except ValueError:
            return None
    return None


def _visible_word_count(response: Mapping[str, Any]) -> int:
    """Count rendered candidate prose, IDs, titles, and control labels.

    Machine metadata such as status, action enum values, and numeric budget
    fields is intentionally not counted as displayed prose.  IDs are counted
    because they are reviewer-visible labels.
    """

    total = 0

    def add(value: Any) -> None:
        nonlocal total
        if isinstance(value, str):
            total += _word_count(value)

    for key in ("location_id", "candidate_title", "item_title", "excerpt", "cut_marker", "error"):
        add(response.get(key))
    for item in response.get("outline", []):
        add(item.get("id"))
        add(item.get("title"))
    for control in response.get("controls", []):
        add(control.get("label"))
        add(control.get("id"))
        add(control.get("title"))
    return total


class ReaderSession:
    """A deterministic state machine whose only public content is exposure."""

    def __init__(
        self,
        candidate: _FrozenCandidate,
        config: TrialConfig,
        *,
        log_file: str | os.PathLike[str] = DEFAULT_LOG_PATH,
        clear_log: bool = True,
    ) -> None:
        self._candidate = candidate
        self._config = config
        self._log_file = str(log_file)
        self._remaining_seconds = config.budget_seconds
        self._current = _Frame(candidate.main_ids[0])
        self._stack: list[_Frame] = []
        self._view_mode = ViewMode.NODE
        self._outline_cursor = 0
        self._jumpable_main_ids: set[str] = {candidate.main_ids[0]}
        self._started = False
        self._terminal_reason: TerminalReason | None = None
        self._terminal_response: dict[str, Any] | None = None
        self._log_sequence = 0
        if clear_log:
            self._reset_log()

    @classmethod
    def from_packet(
        cls,
        packet: Mapping[str, Any] | str | bytes,
        *,
        config: TrialConfig | None = None,
        log_file: str | os.PathLike[str] = DEFAULT_LOG_PATH,
    ) -> "ReaderSession":
        selected_config = config if config is not None else TrialConfig()
        if not isinstance(selected_config, TrialConfig):
            raise TypeError("config must be a TrialConfig")
        candidate = _parse_packet(packet)
        session = cls(candidate, selected_config, log_file=log_file)
        session._validate_displayability()
        return session

    @classmethod
    def from_state_dict(cls, state: Mapping[str, Any]) -> "ReaderSession":
        if not isinstance(state, Mapping) or set(state) != {
            "state_version",
            "packet",
            "config",
            "log_file",
            "remaining_seconds",
            "current",
            "stack",
            "view_mode",
            "outline_cursor",
            "jumpable_main_ids",
            "started",
            "terminal_reason",
            "terminal_response",
            "log_sequence",
        }:
            raise StateValidationError("serialized state has unexpected or missing fields")
        if state["state_version"] != STATE_VERSION:
            raise StateValidationError("unsupported serialized state version")
        try:
            candidate = _parse_packet(state["packet"])
            config = TrialConfig.from_state(state["config"])
            log_file = state["log_file"]
            if not isinstance(log_file, str) or not log_file:
                raise StateValidationError("invalid serialized log path")
            session = cls(candidate, config, log_file=log_file, clear_log=False)
            session._validate_displayability()
            session._remaining_seconds = Fraction(str(state["remaining_seconds"]))
            session._current = _Frame.from_state(state["current"])
            stack_value = state["stack"]
            if not isinstance(stack_value, list):
                raise StateValidationError("invalid serialized stack")
            session._stack = [_Frame.from_state(frame) for frame in stack_value]
            session._view_mode = ViewMode(state["view_mode"])
            outline_cursor = state["outline_cursor"]
            if isinstance(outline_cursor, bool) or not isinstance(outline_cursor, int):
                raise StateValidationError("invalid serialized outline cursor")
            session._outline_cursor = outline_cursor
            jumpable = state["jumpable_main_ids"]
            if not isinstance(jumpable, list) or any(not isinstance(item, str) for item in jumpable):
                raise StateValidationError("invalid serialized jump set")
            session._jumpable_main_ids = set(jumpable)
            session._started = state["started"]
            if not isinstance(session._started, bool):
                raise StateValidationError("invalid serialized started flag")
            terminal_reason = state["terminal_reason"]
            session._terminal_reason = (
                None if terminal_reason is None else TerminalReason(terminal_reason)
            )
            terminal_response = state["terminal_response"]
            if terminal_response is not None and not isinstance(terminal_response, dict):
                raise StateValidationError("invalid serialized terminal response")
            session._terminal_response = terminal_response
            log_sequence = state["log_sequence"]
            if isinstance(log_sequence, bool) or not isinstance(log_sequence, int) or log_sequence < 0:
                raise StateValidationError("invalid serialized log sequence")
            session._log_sequence = log_sequence
            session._validate_restored_state()
            return session
        except StateValidationError:
            raise
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            raise StateValidationError("invalid serialized reader state") from exc

    def _validate_displayability(self) -> None:
        """Reject labels that could never fit instead of hiding them silently."""

        cap = self._config.max_display_words
        nodes = dict(self._candidate.nodes)
        for node_id, node in self._candidate.nodes:
            envelope = {
                "location_id": node_id,
                "controls": self._general_controls(
                    include_continue=True, can_return=node.kind is not NodeKind.MAIN
                ),
            }
            # Headers use the controls actually rendered on entry. An
            # empty final node has no continuation work; outline pages do.
            header = dict(
                envelope,
                item_title=node.title,
                controls=self._general_controls(
                    include_continue=bool(
                        node.text_words
                        or node.child_ids
                        or (node.kind is NodeKind.MAIN and node_id != self._candidate.main_ids[-1])
                    ),
                    can_return=node.kind is not NodeKind.MAIN,
                ),
            )
            if node_id == self._candidate.main_ids[0]:
                header["candidate_title"] = self._candidate.title
            if not self._can_fit(header, cap):
                raise PacketValidationError(f"header cannot fit display cap for node {node_id}")
            # A title-only first page is allowed, but continuation must be
            # able to expose at least one word. The cut marker is optional
            # when it would prevent whole-word progress.
            minimum_text = min(len(node.text_words), 1)
            if _visible_word_count(envelope) + minimum_text > cap:
                raise PacketValidationError(f"text cannot fit display cap for node {node_id}")
            for child_id in node.child_ids:
                child = nodes[child_id]
                trial = dict(envelope)
                trial["controls"] = envelope["controls"] + [self._child_control(child)]
                if not self._can_fit(trial, cap):
                    raise PacketValidationError(
                        f"child control cannot fit display cap for node {child_id}"
                    )
            for main_id in self._candidate.main_ids:
                if main_id == node_id:
                    continue
                main = nodes[main_id]
                trial = dict(envelope, outline=[{"id": main.id, "title": main.title}])
                if not self._can_fit(trial, cap):
                    raise PacketValidationError(
                        f"outline item cannot fit display cap from node {node_id}"
                    )

    def _validate_restored_state(self) -> None:
        valid_ids = {node_id for node_id, _ in self._candidate.nodes}
        if self._current.node_id not in valid_ids:
            raise StateValidationError("serialized current node is unknown")
        for frame in self._stack:
            if frame.node_id not in valid_ids:
                raise StateValidationError("serialized stack node is unknown")
        if not 0 <= self._outline_cursor <= len(self._candidate.main_ids):
            raise StateValidationError("serialized outline cursor is out of range")
        if not self._jumpable_main_ids <= set(self._candidate.main_ids):
            raise StateValidationError("serialized jump target is not a main node")
        if self._remaining_seconds < 0:
            raise StateValidationError("serialized budget is negative")

    def _reset_log(self) -> None:
        path = Path(self._log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8"):
            pass

    def _append_log(
        self,
        *,
        request: Mapping[str, Any],
        response: Mapping[str, Any] | None,
        exposed: bool,
    ) -> None:
        path = Path(self._log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "event": "reader_packet",
            "exposed": exposed,
            "request": dict(request),
            "response": response,
            "sequence": self._log_sequence,
        }
        self._log_sequence += 1
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, sort_keys=True, separators=(",", ":")))
            stream.write("\n")

    def _wire_response(self, response: dict[str, Any]) -> dict[str, Any]:
        response["remaining_seconds"] = _fraction_to_wire(self._remaining_seconds)
        response["displayed_words"] = _visible_word_count(response)
        if response["displayed_words"] > self._config.max_display_words:
            raise RuntimeError("internal response exceeded display cap")
        return response

    def _word_cap(self) -> int:
        budget_words = (self._remaining_seconds * self._config.words_per_second).numerator // (
            self._remaining_seconds * self._config.words_per_second
        ).denominator
        return min(self._config.max_display_words, budget_words)

    def _charge_display(self, response: dict[str, Any]) -> dict[str, Any]:
        response = self._wire_response(response)
        displayed_words = response["displayed_words"]
        if displayed_words > self._word_cap():
            # A response that cannot be paid for must not leak a partial
            # packet.  The next response is the same content-free terminal
            # envelope as every later request.
            self._terminal_reason = TerminalReason.EXHAUSTED
            return self._terminal()
        self._remaining_seconds -= Fraction(displayed_words, self._config.words_per_second)
        if self._remaining_seconds < 0:
            raise RuntimeError("internal display charge exceeded budget")
        response["remaining_seconds"] = _fraction_to_wire(self._remaining_seconds)
        if self._remaining_seconds == 0 and self._terminal_reason is None:
            # The packet returned here is the last permitted exposure.  The
            # next request receives a content-free terminal packet.
            self._terminal_reason = TerminalReason.EXHAUSTED
        return response

    def _charge_action(self) -> bool:
        if self._remaining_seconds < self._config.action_seconds:
            self._remaining_seconds = Fraction(0)
            self._terminal_reason = TerminalReason.EXHAUSTED
            return False
        self._remaining_seconds -= self._config.action_seconds
        return True

    def _terminal(self) -> dict[str, Any]:
        if self._terminal_response is None:
            response = {
                "status": ResponseStatus.TERMINAL.value,
                "terminal_reason": self._terminal_reason.value
                if self._terminal_reason is not None
                else TerminalReason.EXHAUSTED.value,
                "remaining_seconds": _fraction_to_wire(self._remaining_seconds),
                "displayed_words": 0,
            }
            self._terminal_response = response
        return dict(self._terminal_response)

    def _denied(self, error: str) -> dict[str, Any]:
        response = {
            "status": ResponseStatus.DENIED.value,
            "error": error,
            "remaining_seconds": _fraction_to_wire(self._remaining_seconds),
            "displayed_words": 0,
        }
        return self._charge_display(response)

    def _base_response(self) -> dict[str, Any]:
        node = self._candidate.node(self._current.node_id)
        if node.kind is NodeKind.MAIN:
            # The current location is necessarily visible, so it is a
            # legitimate later jump target even when the first packet was a
            # truncated node excerpt.
            self._jumpable_main_ids.add(node.id)
        return {
            "status": ResponseStatus.ACTIVE.value,
            "location_id": node.id,
            "location_kind": node.kind.value,
        }

    def _node_index(self, node_id: str) -> int:
        return self._candidate.main_ids.index(node_id)

    def _has_pending_controls(self, frame: _Frame | None = None) -> bool:
        selected = frame if frame is not None else self._current
        node = self._candidate.node(selected.node_id)
        return any(child_id not in selected.exposed_child_ids for child_id in node.child_ids)

    def _has_text_remaining(self, frame: _Frame | None = None) -> bool:
        selected = frame if frame is not None else self._current
        node = self._candidate.node(selected.node_id)
        return selected.text_cursor < len(node.text_words)

    def _has_next_main(self) -> bool:
        node = self._candidate.node(self._current.node_id)
        return node.kind is NodeKind.MAIN and self._node_index(node.id) < len(self._candidate.main_ids) - 1

    def _control_label(self, action: Action, target_id: str | None = None) -> str:
        return action.value if target_id is None else f"{action.value} {target_id}"

    def _general_controls(self, *, include_continue: bool, can_return: bool | None = None) -> list[dict[str, Any]]:
        controls: list[dict[str, Any]] = [
            {"action": Action.CONTENTS.value, "label": self._control_label(Action.CONTENTS)}
        ]
        if include_continue:
            controls.append(
                {"action": Action.CONTINUE.value, "label": self._control_label(Action.CONTINUE)}
            )
        if can_return is None:
            can_return = bool(self._stack)
        if can_return:
            controls.append(
                {"action": Action.RETURN.value, "label": self._control_label(Action.RETURN)}
            )
        controls.append(
            {"action": Action.FINISH.value, "label": self._control_label(Action.FINISH)}
        )
        return controls

    def _child_control(self, child: _FrozenNode) -> dict[str, Any]:
        action = Action.INSPECT if child.kind is NodeKind.CHECK else Action.ENTER
        return {
            "action": action.value,
            "label": self._control_label(action, child.id),
            "id": child.id,
            "title": child.title,
        }

    def _can_fit(self, response: Mapping[str, Any], cap: int) -> bool:
        return _visible_word_count(response) <= cap

    def _add_new_child_controls(self, response: dict[str, Any], *, cap: int) -> None:
        node = self._candidate.node(self._current.node_id)
        # Previously shown destinations stay authorized on this visit, but
        # need not be repeated on every page. Prioritize unseen controls.
        child_ids = sorted(
            node.child_ids, key=lambda child_id: child_id in self._current.exposed_child_ids
        )
        for child_id in child_ids:
            trial = dict(response)
            trial["controls"] = response["controls"] + [
                self._child_control(self._candidate.node(child_id))
            ]
            if self._can_fit(trial, cap):
                response["controls"] = trial["controls"]
                self._current.exposed_child_ids.add(child_id)

    def _append_text_chunk(
        self,
        response: dict[str, Any],
        *,
        cap: int,
        include_title: bool,
        include_candidate_title: bool,
    ) -> None:
        node = self._candidate.node(self._current.node_id)
        show_title = include_title and not self._current.title_shown
        if include_candidate_title:
            response["candidate_title"] = self._candidate.title
        if show_title:
            response["item_title"] = node.title
        pending = self._has_text_remaining() or self._has_pending_controls()
        response["controls"] = self._general_controls(
            include_continue=pending or self._has_next_main()
        )
        if not self._can_fit(response, cap):
            raise _DisplayUnavailable("response floor exceeded display cap")

        remaining_capacity = cap - _visible_word_count(response)
        text_remaining = node.text_words[self._current.text_cursor :]
        chunk_size = min(len(text_remaining), remaining_capacity)
        if len(text_remaining) > remaining_capacity and remaining_capacity > _word_count(CUT_MARKER):
            chunk_size = remaining_capacity - _word_count(CUT_MARKER)
            response["cut_marker"] = CUT_MARKER
        if chunk_size:
            response["excerpt"] = " ".join(text_remaining[:chunk_size])

        previously_exposed = len(self._current.exposed_child_ids)
        self._add_new_child_controls(response, cap=cap)
        if (
            pending
            and not chunk_size
            and len(self._current.exposed_child_ids) == previously_exposed
            and not show_title
            and not include_candidate_title
        ):
            # The remaining time cannot pay for any new content. Do not
            # repeatedly charge the reader for a page with no progress.
            raise _DisplayUnavailable("remaining budget cannot expose pending content")
        self._current.text_cursor += chunk_size
        if show_title:
            self._current.title_shown = True

    def _render_node(
        self, *, include_title: bool, include_candidate_title: bool = False
    ) -> dict[str, Any]:
        cap = min(self._config.max_display_words, self._word_cap())
        if cap <= 0:
            self._terminal_reason = TerminalReason.EXHAUSTED
            return self._terminal()
        response = self._base_response()
        # Prose gets priority; optional controls use the remaining space.
        try:
            self._append_text_chunk(
                response,
                cap=cap,
                include_title=include_title,
                include_candidate_title=include_candidate_title,
            )
        except _DisplayUnavailable:
            self._terminal_reason = TerminalReason.EXHAUSTED
            return self._terminal()
        return self._charge_display(response)

    def _render_outline(self) -> dict[str, Any]:
        cap = min(self._config.max_display_words, self._word_cap())
        if cap <= 0:
            self._terminal_reason = TerminalReason.EXHAUSTED
            return self._terminal()
        response = self._base_response()
        response["outline"] = []
        include_continue = True
        response["controls"] = self._general_controls(include_continue=include_continue)
        if not self._can_fit(response, cap):
            self._terminal_reason = TerminalReason.EXHAUSTED
            return self._terminal()

        while self._outline_cursor < len(self._candidate.main_ids):
            node_id = self._candidate.main_ids[self._outline_cursor]
            if node_id in self._jumpable_main_ids:
                self._outline_cursor += 1
                continue
            node = self._candidate.node(node_id)
            item = {"id": node.id, "title": node.title}
            trial = dict(response)
            trial["outline"] = list(response["outline"]) + [item]
            trial.pop("cut_marker", None)

            remaining_ids = self._candidate.main_ids[self._outline_cursor + 1 :]
            has_more_after = any(
                remaining_id not in self._jumpable_main_ids
                for remaining_id in remaining_ids
            )
            if has_more_after:
                trial["cut_marker"] = CUT_MARKER
            if not self._can_fit(trial, cap):
                # A single item may fit without a marker. Continue remains
                # visible and can expose the next page.
                if response["outline"]:
                    break
                trial.pop("cut_marker", None)
                if not self._can_fit(trial, cap):
                    break

            response = trial
            self._outline_cursor += 1
            self._jumpable_main_ids.add(node_id)

        has_more = any(
            node_id not in self._jumpable_main_ids
            for node_id in self._candidate.main_ids[self._outline_cursor :]
        )
        if has_more:
            if not response["outline"]:
                self._terminal_reason = TerminalReason.EXHAUSTED
                return self._terminal()
            trial = dict(response, cut_marker=CUT_MARKER)
            if self._can_fit(trial, cap):
                response = trial
        else:
            # Once the outline is complete, continue resumes the current
            # node.  The control stays visible so a truncated outline remains
            # reachable without exposing any hidden title.
            response["controls"] = self._general_controls(include_continue=True)
        if not self._can_fit(response, cap):
            self._terminal_reason = TerminalReason.EXHAUSTED
            return self._terminal()
        return self._charge_display(response)

    def _render_current(self, *, open_title: bool = False) -> dict[str, Any]:
        if self._view_mode is ViewMode.OUTLINE:
            return self._render_outline()
        return self._render_node(
            include_title=open_title,
            include_candidate_title=False,
        )

    def start(self) -> dict[str, Any]:
        if self._started:
            raise RuntimeError("session has already started")
        self._started = True
        response = (
            self._terminal()
            if self._terminal_reason is not None
            else self._render_node(include_title=True, include_candidate_title=True)
        )
        self._append_log(
            request={"action": "start"},
            response=response,
            exposed=response.get("status") == ResponseStatus.ACTIVE.value,
        )
        return response

    def _request_log_value(self, action: Action | None, target_id: str | None) -> dict[str, Any]:
        request: dict[str, Any] = {"action": action.value if action else ERROR_INVALID_ACTION}
        # Do not write a guessed or hidden ID into the reviewer-visible log.
        if target_id is not None:
            request["target_supplied"] = True
            if self._started and (
                target_id in self._jumpable_main_ids or target_id in self._current.exposed_child_ids
            ):
                request["target_id"] = target_id
            else:
                request["target_id"] = "<redacted>"
        return request

    def request(self, request: ReaderRequest) -> dict[str, Any]:
        """Apply one action and return only its newly exposed response."""

        if self._terminal_reason is not None:
            return self._terminal()
        action = _request_action(request.action)
        target_id = request.target_id
        log_request = self._request_log_value(action, target_id)
        if not self._charge_action():
            response = self._terminal()
            self._append_log(request=log_request, response=response, exposed=False)
            return response

        if not self._started:
            response = self._denied(ERROR_NOT_STARTED)
            self._append_log(request=log_request, response=response, exposed=False)
            return response

        if action is None:
            response = self._denied(ERROR_INVALID_ACTION)
            self._append_log(request=log_request, response=response, exposed=False)
            return response

        if action is Action.FINISH:
            self._terminal_reason = TerminalReason.FINISHED
            response = self._terminal()
            self._append_log(request=log_request, response=response, exposed=False)
            return response

        if action is Action.CONTENTS:
            self._view_mode = ViewMode.OUTLINE
            response = self._render_outline()
            self._append_log(
                request=log_request,
                response=response,
                exposed=response.get("status") == ResponseStatus.ACTIVE.value,
            )
            return response

        if action is Action.CONTINUE:
            response = self._handle_continue()
            exposed = response.get("status") == ResponseStatus.ACTIVE.value and (
                "excerpt" in response
                or "item_title" in response
                or "outline" in response
                or bool(response.get("controls"))
            )
            self._append_log(request=log_request, response=response, exposed=exposed)
            return response

        if action is Action.JUMP:
            response = self._handle_jump(target_id)
            self._append_log(
                request=log_request, response=response, exposed=response.get("status") == ResponseStatus.ACTIVE.value
            )
            return response

        if action in (Action.ENTER, Action.INSPECT):
            response = self._handle_child_entry(action, target_id)
            self._append_log(
                request=log_request, response=response, exposed=response.get("status") == ResponseStatus.ACTIVE.value
            )
            return response

        if action is Action.RETURN:
            response = self._handle_return()
            self._append_log(
                request=log_request, response=response, exposed=response.get("status") == ResponseStatus.ACTIVE.value
            )
            return response

        response = self._denied(ERROR_INVALID_ACTION)
        self._append_log(request=log_request, response=response, exposed=False)
        return response

    def _handle_continue(self) -> dict[str, Any]:
        if self._view_mode is ViewMode.OUTLINE:
            if self._outline_cursor < len(self._candidate.main_ids):
                return self._render_outline()
            self._view_mode = ViewMode.NODE

        if self._has_text_remaining() or self._has_pending_controls():
            return self._render_node(include_title=False)

        node = self._candidate.node(self._current.node_id)
        if node.kind is NodeKind.MAIN and self._has_next_main():
            next_index = self._node_index(node.id) + 1
            self._current = _Frame(self._candidate.main_ids[next_index])
            self._view_mode = ViewMode.NODE
            return self._render_node(include_title=True)
        if node.kind is NodeKind.MAIN:
            self._terminal_reason = TerminalReason.COMPLETED
            return self._terminal()
        # A branch/check stays open at its end so return remains explicit.
        return self._render_node(include_title=False)

    def _handle_jump(self, target_id: str | None) -> dict[str, Any]:
        if target_id is None or target_id not in self._jumpable_main_ids:
            return self._denied(ERROR_TARGET_NOT_EXPOSED)
        if target_id not in self._candidate.main_ids:
            return self._denied(ERROR_WRONG_TARGET_KIND)
        self._stack.clear()
        self._current = _Frame(target_id)
        self._view_mode = ViewMode.NODE
        return self._render_node(include_title=True)

    def _handle_child_entry(self, action: Action, target_id: str | None) -> dict[str, Any]:
        if target_id is None or target_id not in self._current.exposed_child_ids:
            return self._denied(ERROR_TARGET_NOT_EXPOSED)
        child = self._candidate.node(target_id)
        expected_kind = NodeKind.CHECK if action is Action.INSPECT else NodeKind.BRANCH
        if child.kind is not expected_kind:
            return self._denied(ERROR_WRONG_TARGET_KIND)
        self._stack.append(self._current)
        self._current = _Frame(target_id)
        self._view_mode = ViewMode.NODE
        return self._render_node(include_title=True)

    def _handle_return(self) -> dict[str, Any]:
        if not self._stack:
            return self._denied(ERROR_NO_RETURN_TARGET)
        self._current = self._stack.pop()
        self._view_mode = ViewMode.NODE
        return self._render_node(include_title=False)

    def to_state_dict(self) -> dict[str, Any]:
        return {
            "state_version": STATE_VERSION,
            "packet": self._candidate.as_mapping(),
            "config": self._config.to_state(),
            "log_file": self._log_file,
            "remaining_seconds": str(self._remaining_seconds),
            "current": self._current.to_state(),
            "stack": [frame.to_state() for frame in self._stack],
            "view_mode": self._view_mode.value,
            "outline_cursor": self._outline_cursor,
            "jumpable_main_ids": sorted(self._jumpable_main_ids),
            "started": self._started,
            "terminal_reason": self._terminal_reason.value if self._terminal_reason else None,
            "terminal_response": self._terminal_response,
            "log_sequence": self._log_sequence,
        }


def _write_json_file(path: str | os.PathLike[str], value: Mapping[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def _read_json_file(path: str | os.PathLike[str]) -> Any:
    try:
        return _parse_json_no_duplicates(Path(path).read_bytes())
    except OSError as exc:
        raise StateValidationError(f"cannot read state or packet: {exc}") from exc


def _parse_cli_command(command: str) -> ReaderRequest:
    try:
        parts = shlex.split(command)
    except ValueError:
        return ReaderRequest(INVALID_ACTION_INPUT)
    if not parts:
        return ReaderRequest(INVALID_ACTION_INPUT)
    name = parts[0]
    if name in {Action.CONTENTS.value, Action.CONTINUE.value, Action.RETURN.value, Action.FINISH.value}:
        if len(parts) != 1:
            return ReaderRequest(INVALID_ACTION_INPUT)
        return ReaderRequest(name)
    if name in {Action.JUMP.value, Action.ENTER.value, Action.INSPECT.value}:
        if len(parts) != 2:
            return ReaderRequest(INVALID_ACTION_INPUT)
        return ReaderRequest(name, parts[1])
    return ReaderRequest(name)


def _emit(response: Mapping[str, Any]) -> None:
    json.dump(response, sys.stdout, sort_keys=True, separators=(",", ":"))
    sys.stdout.write("\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    init_parser = subparsers.add_parser(CliCommand.INIT.value, help="freeze a packet and expose its initial response")
    init_parser.add_argument("--packet", required=True, help="parent-prepared JSON packet")
    init_parser.add_argument("--state-file", required=True, help="private parent-owned state path")
    init_parser.add_argument("--log-file", default=DEFAULT_LOG_PATH)
    init_parser.add_argument("--budget-seconds", default=str(DEFAULT_BUDGET_SECONDS))
    init_parser.add_argument("--words-per-second", type=int, default=DEFAULT_WORDS_PER_SECOND)
    init_parser.add_argument("--action-seconds", default=str(DEFAULT_ACTION_SECONDS))
    init_parser.add_argument("--max-display-words", type=int, default=DEFAULT_MAX_DISPLAY_WORDS)

    act_parser = subparsers.add_parser(CliCommand.ACT.value, help="apply one command to a private state")
    act_parser.add_argument("--state-file", required=True)
    act_parser.add_argument("--command", required=True)

    run_parser = subparsers.add_parser(CliCommand.RUN.value, help="read commands from stdin")
    run_parser.add_argument("--state-file", required=True)
    return parser


def _cli_init(args: argparse.Namespace) -> int:
    packet = _read_json_file(args.packet)
    config = TrialConfig(
        budget_seconds=Fraction(str(args.budget_seconds)),
        words_per_second=args.words_per_second,
        action_seconds=Fraction(str(args.action_seconds)),
        max_display_words=args.max_display_words,
    )
    session = ReaderSession.from_packet(packet, config=config, log_file=args.log_file)
    response = session.start()
    _write_json_file(args.state_file, session.to_state_dict())
    _emit(response)
    return 0


def _load_cli_session(state_file: str) -> ReaderSession:
    state = _read_json_file(state_file)
    return ReaderSession.from_state_dict(state)


def _cli_act(args: argparse.Namespace) -> int:
    session = _load_cli_session(args.state_file)
    response = session.request(_parse_cli_command(args.command))
    _write_json_file(args.state_file, session.to_state_dict())
    _emit(response)
    return 0


def _cli_run(args: argparse.Namespace) -> int:
    session = _load_cli_session(args.state_file)
    for line in sys.stdin:
        response = session.request(_parse_cli_command(line.rstrip("\n")))
        _emit(response)
        _write_json_file(args.state_file, session.to_state_dict())
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    command = CliCommand(args.subcommand)
    if command is CliCommand.INIT:
        return _cli_init(args)
    if command is CliCommand.ACT:
        return _cli_act(args)
    if command is CliCommand.RUN:
        return _cli_run(args)
    parser.error("unknown subcommand")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
