# Deterministic reader-trial packet

The parent prepares this JSON packet and gives it to the harness at session
initialization. The harness validates and freezes it; the Bygone manifest
adapter is outside this contract.

## Packet schema (version 1)

```json
{
  "schema_version": 1,
  "title": "Synthetic change title",
  "main": [
    {
      "id": "main-1",
      "title": "Why this exists",
      "text": "Synthetic explanatory text.",
      "child_ids": ["branch-1", "check-1"]
    }
  ],
  "branches": [
    {
      "id": "branch-1",
      "title": "Tradeoff",
      "text": "Synthetic branch text.",
      "child_ids": []
    }
  ],
  "checks": [
    {
      "id": "check-1",
      "title": "Checks and evidence",
      "text": "Synthetic evidence text.",
      "child_ids": []
    }
  ]
}
```

`main` is an ordered non-empty list. `branches` and `checks` are lists (they
may be empty). Every node has exactly `id`, `title`, `text`, and `child_ids`;
IDs are non-empty, globally unique strings, and child IDs name nodes in the
packet. The graph is acyclic, and every branch/check is reachable from the
ordered main path. `main` nodes are the only entry points. Unknown fields are
rejected. The parent keeps this full packet private. Send the reviewer only
harness responses, never source paths, full YAML/HTML, answer keys, state files,
or the undisclosed remainder of the candidate.

## Python API and command interface

The stdlib API is the source of truth:

The skill directory contains a hyphen, so it is not importable as a
`skills.generate_bygone_tours` package. Add the scripts directory to
`PYTHONPATH` (or to `sys.path`) and import the module by filename:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path("skills/generate-bygone-tours/scripts").resolve()))
from tour_reader_trial import Action, ReaderRequest, ReaderSession, TrialConfig

session = ReaderSession.from_packet(packet, config=TrialConfig())
response = session.start()                         # initial exposure
response = session.request(ReaderRequest(Action.ENTER, target_id="branch-1"))
response = session.request(ReaderRequest(Action.RETURN))
response = session.request(ReaderRequest(Action.FINISH))
```

`Action` values are `contents`, `jump`, `continue`, `enter`, `return`,
`inspect`, and `finish`. `jump` targets a previously exposed contents ID;
`enter` targets a branch control exposed during the current node visit;
`inspect` targets a check control exposed during that visit. Controls may be
paged rather than repeated; their destinations remain usable until leaving
that visit. Returning from a child restores the parent's exposure history;
jumping starts a fresh visit. Invalid or guessed IDs cost the action time but
expose no candidate content. Requests before `start()` are denied, charged,
and logged too; their target IDs are redacted.

The CLI stores parent-owned state and emits only the current response:

```text
python skills/generate-bygone-tours/scripts/tour_reader_trial.py init \
  --packet packet.json --state-file /private/parent/trial.json
python skills/generate-bygone-tours/scripts/tour_reader_trial.py act \
  --state-file /private/parent/trial.json --command "contents"
python skills/generate-bygone-tours/scripts/tour_reader_trial.py run \
  --state-file /private/parent/trial.json
```

`run` reads one command per stdin line and emits one JSON response per line.
Commands are `contents`, `jump ID`, `continue`, `enter ID`, `inspect ID`,
`return`, and `finish`. Initialization-only policy flags are
`--budget-seconds` (300), `--words-per-second` (3), `--action-seconds` (5),
and `--max-display-words` (120); they cannot be changed after `init`.
`--log-file` defaults to `/tmp/tour-quality-harness.log`.
Use a distinct log and state path for each trial; initialization resets its log.

For a delegated skim trial, the parent runs `init`, saves its emitted response
as the reader's start packet, and provides a command wrapper that calls `act`
against the fixed parent-owned state. Instruct the reviewer to read only that
start packet, execute the wrapper with allowed commands, and write its report.
It must not inspect the wrapper source, packet, state, logs, repository or other
readers' reports. Give the answer key only to the adjudicator after exposure.

The budget is simulated, not a wall-clock deadline. Displayed prose, headings,
IDs and controls consume words at the configured rate; each request also costs
the configured action time. Machine field names and numeric status metadata do
not count. Responses stop at whole words within the remaining time and display
ceiling. `continue` exposes the remainder of a truncated node or outline; it
cannot restore the budget. Prose takes priority over child controls, which
are paged into the remaining space with unseen controls first. A title-only
initial page is possible at small display caps. Initialization rejects caps
that cannot fit a full header, a single child control, or an outline item
with the required navigation controls. A truncation marker appears only when
it fits; `continue` remains available for pending content. Report actual
displayed words, actions, remaining
time and whether the reader finished voluntarily, completed the path or ran
out of budget. A short tour fitting the full budget does not demonstrate
selective main-path reading.

The state file is private parent state by procedure: shared filesystem access
is not a technical security boundary. A reviewer receives only the emitted
response and may submit only an allowed command. Responses never include
hidden text, omitted descendants, the serialized packet, or source paths.
Every exposed packet and every denied request is logged deterministically;
after `finish`, natural `completed` end, or budget exhaustion no further
candidate content or controls are exposed. Natural completion is distinct
from budget exhaustion: it reports `terminal_reason: "completed"` while time
may remain.
