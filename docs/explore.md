# Explore with Bygone

Explore is the standalone workspace for investigating differences without a
prescribed reading order.

## Start a comparison

- The **File** menu contains the familiar new/open/save lifecycle. **New Blank
  Comparison** opens two writable blank panels without source paths.
- **File → Compare Files…** accepts one or more files. Select one item at a time when
  the files live in different folders, or select several together. Two files open a side-by-side
  comparison; additional files open the focused multi-panel strip. Cancel the second
  file picker to review your first selection and choose **Open File**. The summary
  also offers **Select More…** and **Add Blank Panel**; add blank panels repeatedly
  to include as many as you need before choosing **Compare**.
- **File → Compare Directories…** uses the same additive selection flow for two or
  more directory trees.
- Drag files or directories into the window for the same selection-count
  behavior.
- Start the CLI without paths outside a Git repository to get the same blank
  comparison. Inside a repository, a no-path launch opens Git directory history
  for the current directory.

Writable filesystem panels are labeled **Writable file**. Git revisions,
history, tours, and supplied snapshots are labeled **Read-only snapshot**.
Replace and save operations are unavailable for read-only content.

Pass `--read-only` anywhere in a desktop launch command to keep otherwise-live
files visible and refreshable without allowing edits or saves. For example,
`bygone --read-only --diff old.txt current.txt` and
`bygone -C repo --git-diff HEAD WORKTREE --read-only` label their live sources
**Read-only file**. The restriction remains in effect when the session refreshes;
it does not change new comparisons opened later from the app menus.

## Ask Git questions

- **File → View File or Directory History…** follows one path through commits and
  supported index/worktree states.
- **Git → Review Branch Change…** accepts a head and optional base ref, compares the
  head with its merge base, and opens a deterministic overview before the complete
  changed-file inventory. **Start here** identifies one production entry point when
  the range supports a reliable choice, **Pay attention** keeps the first-pass
  production set small, and **Usually skip** collapses mechanical and background
  files without removing them. Use **Files** to reach the full directory tree.
- **Git → Compare Revisions…** accepts two or more refs, including `INDEX` and
  `WORKTREE`, matching CLI `--git-diff`.

In a revision comparison, committed refs and `INDEX` are read-only snapshots.
`WORKTREE` (also accepted as `WORKDIR` or `WORKINGTREE`) is the live repository
tree and is writable unless the launch uses `--read-only`. For example,
`bygone -C repo --git-diff HEAD WORKTREE`
opens the HEAD snapshot on the left and editable worktree files on the right;
saving updates the repository file, including recreating a deleted file. The
directory inventory follows `git ls-files -co --exclude-standard`, so ignored
files and `.git` internals are not included.

Branch exploration uses committed content. Dirty index and worktree changes
are reported separately and are never silently folded into a commit snapshot.

## Navigate and search

The focused strip shows an adjacent pair when space permits and one readable
panel on narrow windows. Use the strip buttons, panel headers, gutters, wheel,
or `Alt+Left`/`Alt+Right` to change focus.

In a file comparison panel strip, drag a panel title to move it, or open its **⋮** menu and choose
**Move left** or **Move right**. Hold a drag near either edge to reach hidden
panels; press `Escape` to cancel. Edits, undo history, and save destinations
travel with the panel. Adjacent diffs and copy arrows follow the new order.
Comparisons built from the commit selector keep revision order and cannot be
rearranged. Explicitly opened comparison panels (including command-line revision
comparisons) can still be moved. History and authored tours keep their original order.

- `Cmd/Ctrl+F` searches the active pane.
- `Cmd/Ctrl+Shift+F` searches either the panes currently displayed by the strip
  or every loaded panel in the comparison, using the explicit scope selector.
- `Cmd/Ctrl+H` replaces only in the active writable pane.
- `Alt+Z` toggles long-line wrapping.
- `Cmd/Ctrl+R` refreshes sessions whose source can be rebuilt safely.

Search results identify the panel and line they came from. In a directory or
branch session, choose **Current change set** to search changed text files that are not
currently open; selecting a result opens its comparison and reveals the exact
side and line.

While viewing one file's history, choose **Git history** and then select the
query meaning: **Content occurrence** finds every revision snapshot containing
the text, while **Introduction or removal** finds revisions where the number of
matches changed. Selecting a result opens that exact parent-to-commit comparison.

Use **Edit → Search in Files…** for a read-only filesystem search rooted at a
directory you choose. It supports literal or regular-expression queries,
case and whole-word matching, include/exclude globs, hidden files, ignore-file
policy, cancellation, and explicit result limits. It requires ripgrep 14 or
newer; **Help → Repository Search Status…** reports the detected capability.
The [search scopes and semantics](./search.md) reference records the different
engines, options, limits, provenance, and stale-result rules.

## Move into Present

**Present Current Branch** creates a guided tour of the committed branch range;
**Present Branch or Ref…** accepts the same optional head and base refs as the
CLI.
**File → Open Authored Tour…** opens a checked and compiled `.bygone` narrative in
its own presentation window, leaving the Explore window available.
