#!/usr/bin/env python3
"""Focused stdlib tests for the deterministic reader-trial harness."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from tour_reader_trial import (  # noqa: E402
    Action,
    PacketValidationError,
    ReaderRequest,
    ReaderSession,
    TerminalReason,
    TrialConfig,
)


def _packet(*, long_text: bool = False) -> dict[str, object]:
    main_text = (
        " ".join(f"word-{index}" for index in range(40))
        if long_text
        else "overview text"
    )
    return {
        "schema_version": 1,
        "title": "Synthetic change",
        "main": [
            {
                "id": "main-1",
                "title": "Overview",
                "text": main_text,
                "child_ids": ["branch-1", "check-shared"],
            },
            {
                "id": "main-2",
                "title": "Implementation",
                "text": "implementation text",
                "child_ids": ["check-shared"],
            },
            {
                "id": "main-3",
                "title": "Verification",
                "text": "verification text",
                "child_ids": [],
            },
        ],
        "branches": [
            {
                "id": "branch-1",
                "title": "Tradeoff",
                "text": "branch detail",
                "child_ids": [],
            }
        ],
        "checks": [
            {
                "id": "check-shared",
                "title": "Shared check",
                "text": "",
                "child_ids": [],
            }
        ],
    }


def _controls(response: dict[str, object]) -> list[dict[str, object]]:
    return response.get("controls", [])  # type: ignore[return-value]


def _linear_long_packet() -> dict[str, object]:
    packet = _packet(long_text=True)
    packet["main"] = [  # type: ignore[index]
        dict(node, child_ids=[]) for node in packet["main"]  # type: ignore[index]
    ]
    packet["branches"] = []
    packet["checks"] = []
    return packet


def _outline_packet() -> dict[str, object]:
    return {
        "schema_version": 1,
        "title": "Synthetic outline",
        "main": [
            {
                "id": f"main-{index}",
                "title": f"Section {index}",
                "text": "",
                "child_ids": [],
            }
            for index in range(1, 8)
        ],
        "branches": [],
        "checks": [],
    }


def _single_packet() -> dict:
    packet = _linear_long_packet()
    packet["main"] = [dict(packet["main"][0], text="overview text")]
    return packet


def _fanout_packet(*, text: str) -> dict:
    return {
        "schema_version": 1,
        "title": "Tour",
        "main": [{"id": "m", "title": "Main", "text": text,
                  "child_ids": [f"b{i}" for i in range(24)]}],
        "branches": [
            {"id": f"b{i}", "title": "More detail", "text": "Optional", "child_ids": []}
            for i in range(24)
        ],
        "checks": [],
    }


class ReaderTrialTests(unittest.TestCase):
    def test_candidate_freeze_dag_and_empty_text(self) -> None:
        packet = _packet()
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                packet,
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=Path(directory) / "freeze.log",
            )
            packet["main"][0]["text"] = "private mutation"  # type: ignore[index]
            packet["checks"][0]["title"] = "private title mutation"  # type: ignore[index]

            first = session.start()
            self.assertNotIn("private", json.dumps(first))
            self.assertEqual(first["item_title"], "Overview")

            inspected = session.request(
                ReaderRequest(Action.INSPECT, target_id="check-shared")
            )
            self.assertEqual(inspected["location_id"], "check-shared")
            self.assertNotIn("excerpt", inspected)

            returned = session.request(ReaderRequest(Action.RETURN))
            self.assertEqual(returned["location_id"], "main-1")

            session.request(ReaderRequest(Action.CONTENTS))
            jumped = session.request(
                ReaderRequest(Action.JUMP, target_id="main-2")
            )
            self.assertEqual(jumped["location_id"], "main-2")
            shared_again = session.request(
                ReaderRequest(Action.INSPECT, target_id="check-shared")
            )
            self.assertEqual(shared_again["location_id"], "check-shared")

    def test_truncation_continuation_and_no_title_repeat(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _linear_long_packet(),
                config=TrialConfig(
                    budget_seconds=100,
                    action_seconds=1,
                    max_display_words=12,
                ),
                log_file=Path(directory) / "truncate.log",
            )
            first = session.start()
            self.assertLessEqual(first["displayed_words"], 12)
            self.assertEqual(first["item_title"], "Overview")
            self.assertIn("cut_marker", first)
            self.assertEqual(first["excerpt"].split(), ["word-0", "word-1", "word-2"])

            second = session.request(ReaderRequest(Action.CONTINUE))
            self.assertLessEqual(second["displayed_words"], 12)
            self.assertNotIn("item_title", second)
            self.assertEqual(
                second["excerpt"].split(),
                ["word-3", "word-4", "word-5", "word-6", "word-7", "word-8"],
            )
            self.assertNotIn("word-9", first["excerpt"])

            for _ in range(20):
                if second["status"] != "active":
                    break
                second = session.request(ReaderRequest(Action.CONTINUE))
            self.assertTrue(
                second["status"] in {"active", "terminal"},
                second,
            )

    def test_truncated_outline_continuation_keeps_later_jumps_reachable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _outline_packet(),
                config=TrialConfig(action_seconds=1, max_display_words=12),
                log_file=Path(directory) / "outline.log",
            )
            session.start()
            first = session.request(ReaderRequest(Action.CONTENTS))
            self.assertIn("cut_marker", first)
            self.assertNotIn({"id": "main-7", "title": "Section 7"}, first["outline"])

            second = session.request(ReaderRequest(Action.CONTINUE))
            self.assertIn("cut_marker", second)
            self.assertNotIn({"id": "main-7", "title": "Section 7"}, second["outline"])

            third = session.request(ReaderRequest(Action.CONTINUE))
            self.assertNotIn("cut_marker", third)
            self.assertIn({"id": "main-7", "title": "Section 7"}, third["outline"])
            jumped = session.request(ReaderRequest(Action.JUMP, target_id="main-7"))
            self.assertEqual(jumped["location_id"], "main-7")

    def test_budget_exhaustion_is_terminal_and_final(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_file = Path(directory) / "budget.log"
            session = ReaderSession.from_packet(
                _packet(long_text=True),
                config=TrialConfig(
                    budget_seconds=8,
                    action_seconds=5,
                    max_display_words=20,
                ),
                log_file=log_file,
            )
            first = session.start()
            self.assertEqual(first["status"], "active")
            exhausted = session.request(ReaderRequest(Action.CONTINUE))
            self.assertEqual(exhausted["status"], "terminal")
            self.assertEqual(exhausted["terminal_reason"], TerminalReason.EXHAUSTED.value)
            before = log_file.read_bytes()
            again = session.request(ReaderRequest(Action.CONTENTS))
            self.assertEqual(again, exhausted)
            self.assertEqual(log_file.read_bytes(), before)

    def test_branch_return_and_previously_exposed_controls_persist(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _packet(long_text=True),
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=Path(directory) / "branch.log",
            )
            first = session.start()
            first_ids = {
                control.get("id")
                for control in _controls(first)
                if control.get("id") is not None
            }
            self.assertEqual(first_ids, set())
            self.assertIn("excerpt", first)

            continued = session.request(ReaderRequest(Action.CONTINUE))
            continued_ids = {
                control.get("id")
                for control in _controls(continued)
                if control.get("id") is not None
            }
            self.assertEqual(continued_ids, {"branch-1", "check-shared"})

            entered = session.request(
                ReaderRequest(Action.ENTER, target_id="branch-1")
            )
            self.assertEqual(entered["location_id"], "branch-1")
            returned = session.request(ReaderRequest(Action.RETURN))
            self.assertEqual(returned["location_id"], "main-1")
            self.assertEqual(
                {
                    control.get("id")
                    for control in _controls(returned)
                    if control.get("id") is not None
                },
                continued_ids,
            )

    def test_high_fanout_preserves_prose_and_pages_all_controls(self) -> None:
        for text in ("Important behavior must be read.", " ".join(f"word-{i}" for i in range(200))):
            with self.subTest(text_words=len(text.split())), tempfile.TemporaryDirectory() as directory:
                packet = _fanout_packet(text=text)
                session = ReaderSession.from_packet(
                    packet, log_file=Path(directory) / "fanout.log"
                )
                response = session.start()
                words = []
                exposed_ids = set()
                responses = []
                for _ in range(20):
                    responses.append(response)
                    self.assertLessEqual(response["displayed_words"], 120)
                    words.extend(response.get("excerpt", "").split())
                    exposed_ids.update(c["id"] for c in _controls(response) if "id" in c)
                    if response["status"] == "terminal":
                        break
                    response = session.request(ReaderRequest(Action.CONTINUE))
                self.assertEqual(response["terminal_reason"], TerminalReason.COMPLETED.value)
                self.assertEqual(words, text.split())
                self.assertEqual(exposed_ids, {f"b{i}" for i in range(24)})
                self.assertGreater(response["remaining_seconds"], 0)
                self.assertAlmostEqual(
                    response["remaining_seconds"],
                    300 - 5 * (len(responses) - 1)
                    - sum(r["displayed_words"] for r in responses) / 3,
                )

    def test_paged_control_survives_return_and_serialized_resume(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _fanout_packet(text=""), log_file=Path(directory) / "resume.log"
            )
            first = session.start()
            target = [c["id"] for c in _controls(first) if "id" in c][-1]
            second = session.request(ReaderRequest(Action.CONTINUE))
            self.assertNotIn(target, {c.get("id") for c in _controls(second)})
            session = ReaderSession.from_state_dict(session.to_state_dict())
            entered = session.request(ReaderRequest(Action.ENTER, target))
            self.assertEqual(entered["location_id"], target)
            returned = session.request(ReaderRequest(Action.RETURN))
            self.assertEqual(returned["location_id"], "m")
            again = session.request(ReaderRequest(Action.ENTER, target))
            self.assertEqual(again["location_id"], target)

    def test_small_cap_unmarked_text_progress(self) -> None:
        packet = _single_packet()
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                packet, config=TrialConfig(max_display_words=8),
                log_file=Path(directory) / "small.log",
            )
            first = session.start()
            self.assertLessEqual(first["displayed_words"], 8)
            self.assertNotIn("cut_marker", first)
            self.assertEqual(first["excerpt"], "overview")
            second = session.request(ReaderRequest(Action.CONTINUE))
            self.assertEqual(second["excerpt"], "text")
            self.assertLessEqual(second["displayed_words"], 8)
            self.assertEqual(
                session.request(ReaderRequest(Action.CONTINUE))["terminal_reason"],
                TerminalReason.COMPLETED.value,
            )

    def test_empty_final_header_fits_without_continue(self) -> None:
        packet = _single_packet()
        packet["title"] = "Synthetic change title"
        packet["main"][0].update(title="Overview section", text="")
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                packet, config=TrialConfig(max_display_words=8),
                log_file=Path(directory) / "empty-final.log",
            )
            response = session.start()
            self.assertEqual(response["displayed_words"], 8)
            self.assertEqual(response["item_title"], "Overview section")
            self.assertEqual(
                {c["action"] for c in _controls(response)},
                {Action.CONTENTS.value, Action.FINISH.value},
            )
            self.assertEqual(
                session.request(ReaderRequest(Action.CONTINUE))["terminal_reason"],
                TerminalReason.COMPLETED.value,
            )

    def test_remaining_budget_exposes_words_without_unaffordable_marker(self) -> None:
        packet = _single_packet()
        packet["main"][0]["text"] = " ".join(f"word-{i}" for i in range(40))
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                packet,
                config=TrialConfig(budget_seconds=23, words_per_second=1,
                                   action_seconds=1, max_display_words=8),
                log_file=Path(directory) / "progress.log",
            )
            session.start()
            session.request(ReaderRequest(Action.CONTINUE))
            last_page = session.request(ReaderRequest(Action.CONTINUE))
            self.assertEqual(last_page["excerpt"], "word-3")
            self.assertEqual(last_page["displayed_words"], 5)
            self.assertNotIn("cut_marker", last_page)
            self.assertIn(Action.CONTINUE.value, {c["action"] for c in _controls(last_page)})
            self.assertEqual(last_page["remaining_seconds"], 0)
            exhausted = session.request(ReaderRequest(Action.CONTINUE))
            self.assertNotIn("excerpt", exhausted)
            self.assertEqual(exhausted["terminal_reason"], TerminalReason.EXHAUSTED.value)

    def test_complete_envelopes_rejected_when_undisplayable(self) -> None:
        child_packet = _single_packet()
        child_packet["main"][0]["child_ids"] = ["branch-1"]
        child_packet["branches"] = [
            {"id": "branch-1", "title": "B title", "text": "", "child_ids": []}
        ]
        header_packet = _single_packet()
        header_packet["title"] = "This title takes four"
        branch_packet = _fanout_packet(text="")
        branch_packet["branches"][0]["title"] = "one two three four"
        with tempfile.TemporaryDirectory() as directory:
            for packet, cap in ((child_packet, 8), (header_packet, 8), (branch_packet, 8)):
                with self.subTest(packet=packet["title"], cap=cap):
                    with self.assertRaises(PacketValidationError):
                        ReaderSession.from_packet(
                            packet, config=TrialConfig(max_display_words=cap),
                            log_file=Path(directory) / "invalid.log",
                        )

    def test_outline_item_can_fill_page_without_marker(self) -> None:
        packet = _outline_packet()
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                packet, config=TrialConfig(max_display_words=8),
                log_file=Path(directory) / "outline.log",
            )
            session.start()
            response = session.request(ReaderRequest(Action.CONTENTS))
            ids = []
            for _ in range(6):
                self.assertLessEqual(response["displayed_words"], 8)
                ids.extend(item["id"] for item in response["outline"])
                response = session.request(ReaderRequest(Action.CONTINUE))
            self.assertEqual(ids, [f"main-{i}" for i in range(2, 8)])

    def test_prestart_request_charged_logged_and_redacted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_file = Path(directory) / "prestart.log"
            session = ReaderSession.from_packet(
                _packet(), config=TrialConfig(budget_seconds=100, words_per_second=1, action_seconds=1),
                log_file=log_file,
            )
            response = session.request(ReaderRequest(Action.JUMP, "main-1"))
            self.assertEqual(response["status"], "denied")
            self.assertEqual(response["remaining_seconds"], 98)
            entries = [json.loads(line) for line in log_file.read_text().splitlines()]
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["response"], response)
            self.assertEqual(entries[0]["request"]["target_id"], "<redacted>")
            self.assertEqual(session.start()["status"], "active")

    def test_prestart_exhaustion_cannot_expose_start_packet(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _packet(), config=TrialConfig(budget_seconds=1, action_seconds=2),
                log_file=Path(directory) / "exhausted.log",
            )
            exhausted = session.request(ReaderRequest(Action.CONTENTS))
            self.assertEqual(exhausted["terminal_reason"], TerminalReason.EXHAUSTED.value)
            self.assertEqual(session.start(), exhausted)
            self.assertNotIn("candidate_title", exhausted)

    def test_invalid_id_is_denied_without_hidden_id_exposure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_file = Path(directory) / "invalid.log"
            session = ReaderSession.from_packet(
                _packet(),
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=log_file,
            )
            session.start()
            denied = session.request(
                ReaderRequest(Action.JUMP, target_id="hidden-node")
            )
            self.assertEqual(denied["status"], "denied")
            self.assertNotIn("hidden-node", json.dumps(denied))
            self.assertNotIn("hidden-node", log_file.read_text(encoding="utf-8"))

    def test_finish_and_completed_end_are_distinct_and_final(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _packet(),
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=Path(directory) / "finish.log",
            )
            session.start()
            finished = session.request(ReaderRequest(Action.FINISH))
            self.assertEqual(finished["terminal_reason"], TerminalReason.FINISHED.value)
            self.assertNotIn("controls", finished)
            self.assertEqual(session.request(ReaderRequest(Action.CONTINUE)), finished)

        with tempfile.TemporaryDirectory() as directory:
            session = ReaderSession.from_packet(
                _packet(),
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=Path(directory) / "complete.log",
            )
            session.start()
            session.request(ReaderRequest(Action.CONTINUE))
            session.request(ReaderRequest(Action.CONTINUE))
            session.request(ReaderRequest(Action.CONTINUE))
            completed = session.request(ReaderRequest(Action.CONTINUE))
            self.assertEqual(completed["terminal_reason"], TerminalReason.COMPLETED.value)
            self.assertGreater(completed["remaining_seconds"], 0)
            self.assertEqual(session.request(ReaderRequest(Action.CONTENTS)), completed)

    def test_deterministic_logging(self) -> None:
        trace = [
            ReaderRequest(Action.CONTENTS),
            ReaderRequest(Action.JUMP, target_id="main-2"),
            ReaderRequest(Action.INSPECT, target_id="check-shared"),
            ReaderRequest(Action.RETURN),
        ]
        with tempfile.TemporaryDirectory() as directory:
            first_log = Path(directory) / "first.log"
            second_log = Path(directory) / "second.log"
            first = ReaderSession.from_packet(
                _packet(),
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=first_log,
            )
            second = ReaderSession.from_packet(
                copy.deepcopy(_packet()),
                config=TrialConfig(action_seconds=1, max_display_words=40),
                log_file=second_log,
            )
            first.start()
            second.start()
            for request in trace:
                first.request(request)
                second.request(request)
            self.assertEqual(first_log.read_bytes(), second_log.read_bytes())

    def test_cli_init_and_act_round_trip(self) -> None:
        script = str(SCRIPT_DIR / "tour_reader_trial.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            packet_file = root / "packet.json"
            state_file = root / "state.json"
            log_file = root / "trial.log"
            packet_file.write_text(json.dumps(_packet()), encoding="utf-8")
            init = subprocess.run(
                [
                    sys.executable,
                    script,
                    "init",
                    "--packet",
                    str(packet_file),
                    "--state-file",
                    str(state_file),
                    "--log-file",
                    str(log_file),
                    "--action-seconds",
                    "1",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(json.loads(init.stdout)["status"], "active")
            act = subprocess.run(
                [
                    sys.executable,
                    script,
                    "act",
                    "--state-file",
                    str(state_file),
                    "--command",
                    "finish",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                json.loads(act.stdout)["terminal_reason"],
                TerminalReason.FINISHED.value,
            )


if __name__ == "__main__":
    unittest.main()
