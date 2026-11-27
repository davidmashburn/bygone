# Product surface overview

Use this internal map to locate Bygone's user-facing workflows and host
boundaries. Update it whenever a command, launch form, comparison mode, tour scene,
or release artifact is added or materially changed.

## Product boundaries

- **Explore — desktop:** open-ended file, directory, history, revision,
  multi-panel, and branch-change investigation.
- **Present — desktop/browser:** generated and authored tours with narrative,
  exact source evidence, and one task navigator for Tour, Files, or Commits.
- **VS Code companion:** contextual file comparison and file history near the
  current editor. Repository-, directory-, multi-panel-, and tour-scale work
  should hand off to desktop.
- **CLI and agent tools:** launch automation plus tour context, authoring,
  validation, compilation, schema, and coverage.
- **Development only:** fixtures, smoke/capture modes, generated screenshots,
  and developer tools. These must not appear in production menus or packages.

The shared Monaco renderer supplies diff semantics and presentation. Sharing a
renderer does not make every workflow appropriate in every host.

## Shared workspace

Window typography and chrome colors live in `media/windowTheme.css`, bundled
into the shared renderer for Desktop, browser tours, HTML exports, and VS Code.
Tour presentation styles consume those tokens rather than owning a separate
palette. UI text uses the system sans-serif font; source code keeps its editor
font. VS Code supplies its host theme and font through the existing variables.

Desktop Explore uses **History · Compare · Historical tour · Deconstructed
tour** without requiring an authored document. Missing tour buttons open a
short, editable prompt requesting a v8 tour and referencing the bundled skill and the workspace's
repository, revisions, and selected paths. Read instructions exposes the Markdown;
Save an editable copy and Use my copy support user-owned forks. Desktop prompts
reference a real filesystem path outside the application archive. Browser prompts
name a Markdown attachment to download and supply alongside the prompt; selecting
a local file does not disclose its full path. Custom instructions and prompt drafts
stay in the current workspace; edited prompts are preserved with a reset notice
when the selected instructions change. No model request or shell command runs
automatically. Prompt ranges use exact committed identities or explicitly ask for
a range choice. Existing tour loading remains available.

**History** resolves the comparison's Git ownership and path scope.
Its commit axis includes the selected revisions and their ancestry, including
commits that did not change the active file. File-change markers and numbered
active panels are distinct from unapplied comparison checkboxes. Clear clears
the draft without changing modes. History retains add/remove-panel controls.
**Compare** restores the retained comparison and its navigation. Mode transitions
use the native unsaved-edit guard; writable working files remain writable and
explicit read-only launches stay read-only.

Opening an authored document from this workspace keeps the same native window.
A different repository, range, or scoped context requires confirmation; the
tour is read-only and the original comparison remains available. Explicit
Present launches may use their dedicated window. Browser tour uploads are
validated within the presentation server's existing repository and do not
acquire local-path or desktop-write capabilities. VS Code retains its desktop
handoff boundary.

Legacy v1 presentations retain their authored tour and missing-tour help;
History and Compare explain that a v2-or-newer repository backend is required.

Verification: `test/workspace*.test.js` and the native
`--smoke-test-workspace` launch exercise ownership, range safety, restoration,
prompt behavior, and the normal-mode controls.

## Standalone Explore

| User question | Discovery and launch | Session/source | Mutability and lifecycle | Maturity | Verification |
| --- | --- | --- | --- | --- | --- |
| Start without source material | File → New Blank Comparison; CLI `bygone` outside Git; blank startup | Blank multi-diff | Writable untitled panels; normal undo and dirty state | Core | `testBlankMultiDiffStartsWithTwoEditablePanels` |
| Compare files | File → Compare Files; drag/drop; `bygone left right`; `--diff` | Files, two-way or multi-diff | Files are writable; save, reload, refresh, and external-change policy apply | Core | standalone smoke and multi-diff tests |
| Compare directories | File → Compare Directories; drag/drop; two or more directory arguments | Directory comparison | Directory rows are read-only; writable file drill-down depends on source/review state | Core | directory smoke and directory-diff tests |
| Follow one file or directory through Git | File → View File or Directory History; one path; `--history` | Git commits plus supported index/worktree states | Commits are read-only; worktree/index provenance is explicit | Core | Git history and directory-history tests |
| Compare named revisions | Git → Compare Revisions; `bygone --git-diff <refs…>` | Git blobs/revisions | Read-only snapshots | Core | Git comparison tests and desktop menu contract |
| Explore a branch change | Git → Review Branch Change; `bygone review` | Deterministic start-here overview plus the complete merge-base-to-tip inventory | Read-only review snapshots; attention is a reading-order hint, viewed state remains session-local, and dirty state is reported rather than included | Core | attention-model, branch comparison, review-path, and desktop menu tests |
| Review a GitHub pull request | Git → Review Pull Request; `bygone review <url>` or `--pr <number>` | Verified metadata and immutable merge-base-to-head range, including fork PRs | Read-only snapshots; fetches namespaced refs into a matching full clone or Bygone cache; requires authenticated gh | Core | PR resolver and command tests |
| Search comparison code | Edit → Find or Search Comparison | Active, visible, all loaded panels, unopened changed text snapshots, or one file's Git history | Search is read-only; history distinguishes content occurrence from introduction/removal; Replace requires the active writable model | Core | find, comparison-search, change-set-search, and history-search tests |
| Search or safely replace in a filesystem tree | Edit → Search in Files; explicit directory root | System ripgrep 14+ with include/exclude, hidden, ignore, and result-limit controls | Search is read-only and cancellable; completed case-sensitive literal searches can build an exclusion-aware, revalidated, atomic replacement preview with guarded undo | Optional system capability | repository search/replace contracts, benchmark, and host-protocol tests |
| Choose visible panel count | Visible panels: 2 / 3 / 4 / Fit | Equal-width textual revision panels; one active adjacent comparison | Saved locally; Fit has no count cap beyond available panels and readable width; narrower windows show fewer panels without overwriting the choice; visible Find searches the whole group | Core | focused-strip layout and native density smoke tests |
| Move through a multi-panel comparison | Strip buttons, panel headers, gutters, wheel, or `Alt+Arrow` | Active panel and adjacent pair | Does not change source identity | Core | focused-strip controller and standalone smoke tests |
| Search an authored tour | Presenter search or `Cmd/Ctrl+Shift+F` | Authored narrative plus compiled base/head code snapshots | Read-only; narrative hits navigate scenes/steps and code hits preserve Return to tour | Core | tour-search and presenter-host tests |

File owns new/open/save lifecycle; Edit owns text operations and search; Git
owns revision, branch, and pull request questions; Present changes product area; Navigate owns
movement within the current session, including history movement; View owns
display preferences; Window owns native window lifecycle. Developer fixtures
appear only when Electron is not packaged.

## Standalone Present and browser presenter

| User question | Discovery and launch | Identity/provenance | Mutability | Maturity | Verification |
| --- | --- | --- | --- | --- | --- |
| Explain a branch automatically | Present → Present Current Branch or Present Branch or Ref; `bygone present` | Committed merge-base-to-tip range with a deterministic overview first scene and complete Files navigator | Read-only; authored tours retain their authored order | Core | attention-model, presentation launch, generated-tour, and desktop menu tests |
| Open an authored walkthrough | Present → Open Authored Tour; `bygone present --tour`; VS Code hand-off | Manifest range, scene, step, exact source anchor | Read-only | Core | reproducible example and tour validation tests |
| Assess authored tour coverage | Coverage indicators in the Present sidebar | Distinct hunks referenced by authored walkthrough anchors; v2/v4 Final walkthrough coverage remains separate from deconstructed Explanation assignment completeness | Read-only authoring diagnostics; generated tours have no authored coverage metric | Advanced authoring | v1/v2/v4 coverage and presenter-host tests |
| Listen to a generated or authored tour | Narrative Listen controls; Present → Listen to Tour | Existing manifest narrative segmented locally by scene/step and visible sentence | Read-only device TTS; voice/rate preferences remain local; continuous playback follows tour navigation and direct exploration pauses it | Core | narration model/controller and presenter-host tests |
| Explain a real stack | `stacked-diff` scene | Exact real Git revisions per panel | Read-only | Advanced | `examples/stacked-diff.bygone` |
| Explain a change in conceptual stages | `deconstructed-diff` scene | Explicitly labeled synthetic explanation stages backed by exact hunk IDs | Read-only | Advanced/experimental authoring | `examples/deconstructed-diff.bygone` |
| Browse away from the narration | Files navigator, change navigation | Browsed file versus active tour focus remain distinct | Read-only; Return to Tour restores narrative focus | Core | tour focus and persistent-anchor tests |
| Browse commits or build a comparison while reading | Shared Commits navigator in every mode; check revisions, then Compare selected | All commits reachable from the presentation head; separate file-change markers, tour membership, and numbered loaded panels | Read-only snapshots; checkbox draft does not navigate; History preserves revision columns across files | Core | tour-history backend, stable-axis workspace tests, and browser mode-transition checks |

Tour authoring remains file/CLI/agent driven. The desktop UI opens and presents
tours but does not attempt to duplicate schema-aware authoring forms.

Tour reading is one continuous document: title, chapter headings, scene
overviews, and steps. Scrolling the narrative selects the active passage and
its source evidence; scrolling code does not advance the narrative. The
sidebar is a collapsible outline with separate disclosure and jump controls.
Scene overviews are independent reading stops, and each step includes a
collapsed scene-context disclosure above its text. Opening that disclosure
does not navigate. Keyboard previous/next follows the same document order;
History/Compare round-trips restore the passage and reading scroll position.
There are no title-screen, start-steps, or resume gates. Verification:
`test/tourReading.test.js` and `standalone/tourReadingSmoke.js`.

## VS Code companion

| Command | Intended ownership | Current state | Editing contract | Follow-up |
| --- | --- | --- | --- | --- |
| Compare Active File With / Compare Selected Files / Compare With Selected | VS Code contextual comparison | Independent, restorable editor-area tabs | Trusted local panes use `TextDocument` and `WorkspaceEdit`; non-local panes are read-only | Core |
| View Active File History | VS Code contextual history | Implemented in the editor area | Historical content is read-only; an open unsaved worktree buffer is preserved | Core |
| Open This Comparison in Desktop | Desktop hand-off | Implemented for active local file pairs | No source content crosses the boundary | Core |
| Explore Current Branch in Desktop | Desktop hand-off | Implemented for a local configured executable | No source content crosses the boundary | Disabled for untrusted, remote, and virtual workspaces |
| Present Current Branch in Desktop | Desktop hand-off | Implemented | Read-only presentation | Same launch-contract hardening |
| Open Authored Tour in Desktop | Desktop hand-off | Implemented | Read-only presentation | Same launch-contract hardening |
| Compare Directories / Three or More Files in Desktop | Desktop hand-off | Implemented with local multi-selection | Desktop owns the comparison and writable lifecycle | Keep contextual visibility narrow |
| Legacy in-extension directory, N-panel, and branch-review commands | Desktop-owned | Removed from production contributions | Parallel extension state is not the target product | Internal compatibility code can be removed with the deferred host rewrite |
| Install or Open Desktop App | Setup fallback | Implemented | Not applicable | Opens settings or release downloads when no executable is configured |

The production extension does not contribute test fixtures. The VSIX is checked
against an explicit runtime-file allowlist. VS Code repository search should use
VS Code's native Search rather than another bundled ripgrep process.

## CLI and authoring tools

| Surface | Purpose | Mutability/maturity |
| --- | --- | --- |
| `bygone`, paths, `--diff`, `--history`, `--git-diff`, `--read-only`, `review` | Launch Explore sessions | Core launcher; desktop owns writes; `--read-only` is a persisted capability ceiling for that launch |
| `present` and `present --tour` | Launch Present sessions | Core, read-only presentation |
| `tour context` | Produce a bounded provider-neutral change dossier, with PR intent for `--pr` or a PR positional input; optional `--dependencies` adds static JS/TS evidence | Node CLI authoring support, read-only |
| `dependencies` | Compare committed module edges and identify unchanged consumers, with source navigation links | Experimental Node CLI analysis, read-only except explicit output files; no runtime execution |
| `tour validate`, `compile`, `schema`, and coverage options | Validate exact evidence and build repository-bound manifests | Advanced authoring, read-only except explicit output files |
| `completion` | Generate shell completions from the shared command specification | Supporting tooling |

## Provenance and mutability vocabulary

Two-panel comparisons show immutable status beside the file summary and the
editing toggle in the existing controls row when editing is available. Read-only
status does not reserve a separate toolbar row. Multi-panel comparisons retain
their per-panel provenance, including mixed writable and snapshot panels.

Use these labels consistently:

- **Writable file:** filesystem content and a live `WORKTREE` column participating in dirty, undo,
  save, reload, watcher, and refresh behavior.
- **Read-only file:** live filesystem content intentionally opened with editing
  disabled; external changes and explicit session refresh remain available.
- **Read-only snapshot:** committed Git, history, tour, or supplied content that
  cannot be replaced or saved over a source file.
- **INDEX** and **WORKTREE:** repository work states; do not describe them as
  commits. `INDEX` is a read-only snapshot; `WORKTREE` is live and writable in
  revision comparisons unless the launch uses `--read-only`.
- **Explanation stage:** synthetic deconstructed content; never imply that it
  is a real commit.
- **Real revision:** a panel resolved from an exact Git object identity.

Paths and labels are descriptive; object IDs, source descriptors, and compiled
tour locators are authoritative identities.

## Artifacts and production boundary

| Artifact | Intended contents | Exclusions/check |
| --- | --- | --- |
| VSIX | Extension manifest, extension bundle, shared renderer assets/workers, public docs and icon | `scripts/check-vsix-contents.mjs` rejects unexpected files |
| Desktop packages | Electron host, shared renderer, presenter, runtime assets | Production menus hide fixtures and DevTools |
| npm CLI package | Launcher, CLI/tour runtime, required desktop support | Dry-run package-content validation |
| Compiled tour | Bounded manifest plus exact referenced source evidence | Validation, reproducibility, and coverage checks |

Only open-source Bygone fixtures may be committed to tests, examples,
benchmarks, screenshots, tours, or release artifacts. Do not derive fixtures
from proprietary repositories even if names and paths are removed.

## Update checklist

When changing the product surface:

1. Add or revise the applicable row above.
2. State the owning host, source identity, mutability, and lifecycle behavior.
3. Link a representative automated test or checked-in example.
4. Update command help, menus, package contributions, and user docs together.
5. Verify production packages contain no development or proprietary material.
