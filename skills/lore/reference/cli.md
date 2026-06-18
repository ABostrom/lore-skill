# Lore CLI reference

Full command reference for the `lore` CLI, **verified against Lore CLI 0.8.3+201**. Lore is content-addressed: every payload, tree node, and revision is keyed by its BLAKE3 hash, so most commands accept a **revision** as a (possibly partial) hash signature or, where noted, a branch name.

**Every command accepts `--help`.** Lore is pre-1.0 and changes between minor versions — when a flag isn't listed here, run `lore <command> --help` rather than guessing. CLI verb names do **not** map 1:1 to SDK operation names (see `reference/sdk/model.md`).

## Invocation shape

```
lore [GLOBAL OPTIONS] <command> [SUBCOMMAND] [ARGS]
```

Global options go **before** the command. The repository is the current working directory unless `--repository <path>` is given. Exit `0` = success, non-zero = failure.

Several command families exist under two names: the **top-level** verbs (`status`, `stage`, `commit`, `diff`, `history`, `sync`, `push`, …) are convenience aliases for the corresponding subcommand under `repository`, `file`, `revision`, or `branch` (e.g. `lore commit` == `lore revision commit`, `lore stage` == `lore file stage`, `lore status` == `lore repository status`). They take the same arguments. This reference documents the top-level forms in the workflow sections and the namespaced groups (`file`, `revision`) where they add commands beyond the aliases.

## Global options

Set before the command; they populate the same connection/mode state the SDK's `LoreGlobalArgs` carries.

| Option | Effect |
|---|---|
| `--repository <path>` | Use given path as repository path (default: cwd). |
| `--offline` | Force offline mode — no network round-trips, no lazy fetch. Use for all local-only work. |
| `--remote` | Use remote data. |
| `--local` | Use local data. |
| `--identity <IDENTITY>` | Use given identity. **Required for commit/push** unless a default is set in `.lore/config.toml`. |
| `--log-level <level>` | Set the logging level. |
| `-d`, `--debug` | Enable debug output. |
| `-f`, `--force` | Force the operation if possible. |
| `--dry-run` | Dry run mode — only report what would have changed; perform no changes to the local file system. |
| `-P`, `--no-pager` | Disable pagination. |
| `--non-interactive` | Disable interactive prompts (e.g. per-link commit messages). |
| `--cache` | Cache fragment payloads fetched from remote in the local store. |
| `--max-connections <N>` | Set maximum number of parallel connections. |
| `--file-count-limit <count>` | Set maximum number of parallel files opened. |
| `--file-size-limit <size>` | Set maximum total size in bytes of parallel files opened. |
| `--compress-limit <count>` | Set maximum number of parallel compress operations. |
| `--search-limit <N>` | Set maximum number of revisions to search when matching or finding revisions. |
| `--search-nearest` | Search for the nearest match when matching revisions. |
| `--gc` | Run automatic garbage collection on the local store in the background. |
| `--sync-data` | Force sync data to storage media during flush. |
| `-h`, `--help` | Print help. |
| `-V`, `--version` | Print version (expect `lore 0.8.3+...`). |

---

# Repository lifecycle

## `lore repository` — repository commands

Subcommands: `status`, `info`, `list`, `create`, `clone`, `delete`, `verify`, `dump`, `gc`, `store`, `metadata`, `instance`, `config`, `update-path`.

### `lore repository create <url>` — create a repository in the given directory

```
lore repository create [OPTIONS] <url>
```

`<url>` is **positional** — e.g. `lore://local/name` for an offline local repo. Use `--repository <path>` to pick the on-disk location and `--offline` for a purely local repo.

- `--description <description>` — optional description of repository.
- `--id <id>` — optional ID of repository.
- `--use-shared-store` — use the shared store rather than create a local immutable store.
- `--shared-store-path <PATH>` — use this path rather than the system default as the shared store location.

### `lore repository clone <url> [path]` / `lore clone <url> [path]` — clone a remote repository

Both forms are identical. Clones the remote into `[path]` (default derived from the URL). Online operation.

```
lore clone [OPTIONS] <url> [path]
```

- `--view <view>` — optional client-side view filter file (sparse workspace).
- `--revision <revision>` — optional revision to sync.
- `--branch <branch>` — optional branch to sync (shorthand for a full revision specifier).
- `--bare` — clone without files, only fetch the latest revision tree.
- `--virtual` — clone virtually using the split-write filesystem.
- `--direct-file-write` — write directly to the destination file instead of writing to a temp file and moving into place.
- `--direct-file-io` — use direct file I/O instead of memory mapping files.
- `--layer <repository>` — layer to add.
- `--layer-metadata <key>` — metadata key to link layer revisions with.
- `--prefetch <file>` — file containing a list of files to prefetch.
- `--use-shared-store` / `--shared-store-path <PATH>` — as in `create`.
- `--no-tracking` — clone without local repository tracking (memory-only stores).
- `--root-file <path>` — root files for dependency-based selective clone (only clone these files and their dependencies).
- `--dependency-tag <tag>` — tags to filter dependencies by during dependency-based clone.
- `--dependency-recursive` — follow transitive dependencies recursively.
- `--dependency-depth-limit <depth>` — maximum dependency traversal depth (0 = unlimited) [default: 0].

### Other `repository` subcommands

- `lore repository info [url]` — get info about a repository.
- `lore repository list <url>` — list repositories at a remote URL.
- `lore repository delete <url>` — delete a repository.
- `lore repository update-path` — update the stored path for this instance.
- `lore repository gc` — run a full garbage collection pass on the local repository store.
- `lore repository dump` — dump repository state information. `--path <path>` (start path), `--revision <revision>`, `--max-depth <max-depth>`.
- `lore repository verify [state|fragment]` — verify repository state consistency (`state` is the default). `state`: `--path <path>`, `--heal` (attempt to heal discrepancies in a new staged state). `fragment <HASH>`: `--context <CONTEXT>`, `--heal` (remote only).
- `lore repository store immutable query <ADDRESS>` — query the immutable store for a fragment address; `--recurse` walks subfragments.
- `lore repository config get <KEY>` — read a configuration value.
- `lore repository metadata get [key]` / `set [pairs]...` / `clear` — repository metadata. `set` accepts `--binary` (values are paths to binary files) and `--numeric` (values are u64). `get` with no key lists all.
- `lore repository instance list` / `prune` — list registered instances for this repository / remove stale instance entries.

## `lore status [PATH]...` — show current repository status

Alias for `lore repository status`. Reports the staged revision (if any) plus files and directories currently marked dirty. **By default no filesystem walk runs** — only tracked dirty flags are read, so changes made without prior `lore dirty` or `--scan` will not appear.

```
lore status [OPTIONS] [PATH]...
```

- `--scan` — walk the filesystem under the given paths, reconcile every file against the current revision, and refresh dirty flags (set on detected modifications/adds/deletes, clear stale ones). Refreshed flags are persisted so later `lore stage`/`lore status` calls don't rescan.
- `--check-dirty` — verify already-dirty files against the filesystem without a full scan; clears flags for files whose content still matches. Requires write access.
- `--reset` — drop the existing staged anchor before computing status (combine with `--scan` to scan from a clean slate).
- `--revision-only` — only show revision info, skip all diffs.
- `--count` — count directories and files (staged state if present, else current revision; view-filtered).
- `--targets <file>` — path to a targets file.

## `lore history [LENGTH]` — list revisions of a repository

Alias for `lore revision history`.

```
lore history [OPTIONS] [LENGTH]
```

- `--revision <revision>` — start listing from this revision (default: current branch latest).
- `--branch <branch>` — show branch revisions.
- `--only-branch` — stop when reaching a revision on a different branch (includes the branch-point revision).
- `--oneline` — output each revision on one line.

## `lore diff [paths]...` — show differences between two revisions of a file

Alias for `lore file diff`. Defaults to diffing the current revision against the current filesystem state.

```
lore diff [OPTIONS] [paths]...
```

- `--source <revision>` — source revision to diff from (default: current revision).
- `--target <revision>` — target revision to diff to (default: current filesystem state).
- `--diff3` — produce three-way merge output with conflict markers instead of a two-way unified diff.
- `-U`, `--context <n>` — unchanged context lines around each hunk [default: 3].
- `--ignore-space-at-eol` — treat lines differing only in trailing whitespace as unchanged.
- `--ignore-space-change` — collapse runs of internal whitespace to a single space before comparing.
- `--targets <file>` — path to a targets file.

---

# Staging & committing

## `lore dirty [paths]...` — mark files as dirty

Alias for `lore file dirty`. Marks files dirty so they show up in `lore status` and get picked up by directory-scoped `lore stage`. **No content is read or staged.** Use when an editor/build tool modified files and you want to inform Lore without a full `--scan`. For bulk reconciliation, prefer `lore status --scan` or `lore stage --scan`.

```
lore dirty [OPTIONS] [paths]... [COMMAND]
```

- `--targets <file>` — path to a targets file.
- `lore dirty move <from> <to>` — mark a file as moved (dirty).
- `lore dirty copy <from> <to>` — mark a file as copied (dirty).

## `lore stage <paths>` — stage changes for commit

Alias for `lore file stage`. Staging behaviour depends on the path type:

- **Directory path** (including `.`): stages only files **already marked dirty** under that directory. No filesystem walk; clean or unmarked files are skipped. Mark files first with `lore dirty` (or `lore status --scan`), or pass `--scan` to discover and stage in one pass.
- **Specific file path**: checked against the filesystem and staged if on-disk content differs from the current revision, **regardless of its dirty flag**.

```
lore stage [OPTIONS] <paths|--targets <file>>
lore stage [OPTIONS] <COMMAND>
```

- `--scan` — walk the filesystem under the given paths; mark modified/added/deleted files dirty and stage them in one pass. Equivalent to `lore status --scan` followed by `lore stage`, in a single traversal. Use when changes were made externally or to recover after losing dirty state.
- `--case <case>` — case-change handling: `error` (error on case mismatch), `keep` (keep current case in repo, update filesystem), `rename` (rename case in repo, keep filesystem).
- `--targets <file>` — path to a targets file.

Subcommands:
- `lore stage move <from> <to>` — move or rename a file or directory.
- `lore stage merge <paths>` — stage as a merge.

## `lore unstage <paths>` — unstage changes to a file or directory

Alias for `lore file unstage`. `--targets <file>` for a targets file.

## `lore reset <paths>` — reset changes to a file or directory

Alias for `lore file reset`. Discards local changes, resetting paths to the current (or specified) revision.

```
lore reset [OPTIONS] <paths|--targets <file>>
```

- `--purge` — delete untracked files.
- `--revision <revision>` — revision to reset files to.
- `--last-merged-from <branch>` — reset to the last point of merge from this branch, or the branch point if no merge has happened.
- `--targets <file>` — path to a targets file.

## `lore commit <MESSAGE>` — commit the staged revision

Alias for `lore revision commit`. The **commit message is a positional argument** — there is no `-m` flag. A fresh install has no default identity, so the global `--identity <id>` is required unless one is configured.

```
lore commit [OPTIONS] <MESSAGE>
```

- `--stats` — print stats.
- `--link <LINK>` — commit only changes in this linked repository (mount path relative to repo root).
- `--link-message <PATH> <MESSAGE>` — per-link commit message (two values; repeatable).
- `--layer <LAYER>` — commit only changes in this layer (mount path relative to repo root).
- `--layer-message <PATH> <MESSAGE>` — per-layer commit message (two values; repeatable).

Example: `lore commit 'Fix asset import' --identity me@example.com`

---

# Branches & revisions

## `lore branch` — branch commands

Subcommands: `list`, `info`, `create`, `switch`, `push`, `merge`, `diff`, `archive`, `reset`, `protect`, `unprotect`, `latest`, `metadata`.

- `lore branch list` — list available branches. `--archived` includes archived local branches.
- `lore branch info [branch]` — get info about the given branch.
- `lore branch create <branch>` — create a new branch. `--id <id>` sets an explicit hex-encoded 16-byte branch identifier.
- `lore branch switch <branch> [revision]` — switch to a different branch. `--dry-run` (report only), `--local` (keep last local latest, don't sync from remote; implied by offline mode), `--reset` (reset local modified files to the incoming revision), `--bare` (update anchor tracking only without modifying/verifying files).
- `lore branch push [branch]` — push commits to remote (see `lore push`). `--fast-forward-merge` allows the server to fast-forward merge if the target head has moved.
- `lore branch diff <target>` — diff two branches via their common-ancestor base revision. `--source <source>` names the source branch; `--auto-resolve` attempts auto-resolution of conflicts.
- `lore branch archive <branch>` — archive an existing branch.
- `lore branch reset <revision>` — reset the local latest pointer for a branch. `--branch <branch>` selects the branch (default: current).
- `lore branch protect <branch>` / `lore branch unprotect <branch>` — protect a branch from direct pushes / remove that protection.
- `lore branch latest list [LIMIT]` — list latest-pointer history entries. `--branch <branch>` to query a specific branch.
- `lore branch metadata get [key]` / `set` / `clear` — branch metadata (`get` with no key lists all).

### `lore branch merge` — merge two branches

```
lore branch merge [OPTIONS] <branch|--id <branch-id>>
lore branch merge [OPTIONS] <COMMAND>
```

Merges the named source branch into the current branch. `--id <branch-id>` identifies the source by ID; `--message <MESSAGE>` overrides the auto-commit message when no conflicts arise.

Subcommands:
- `lore branch merge into <branch|--id <branch-id>> <MESSAGE>` — merge the **current** branch *into* the named target branch. `<MESSAGE>` is positional. `--link <LINK>` merges only a specific linked repository at the given mount path; `--ignore-links` merges only the main repository.
- `lore branch merge start <branch|--id <branch-id>>` — start an interactive merge process. `--message <MESSAGE>`, `--no-commit` (disable auto-commit even with no conflicts), `--dry-run`, `--link <LINK>`, `--ignore-links`.
- `lore branch merge resolve [paths]...` — resolve the merge. Subcommands `mine` (resolve using my changes) and `theirs` (resolve using their changes); `--targets <file>`.
- `lore branch merge unresolve <paths>` — mark the merge unresolved.
- `lore branch merge restart <paths>` — restart the merge, resetting current merge state.
- `lore branch merge abort` — abort the merge process. `--link <LINK>`, `--ignore-links` (keep link pin updates).

## `lore revision` — revision commands

Subcommands: `history`, `info`, `commit`, `amend`, `sync`, `bisect`, `diff`, `find`, `restore`, `cherry-pick`, `revert`, `metadata`.

- `lore revision history [LENGTH]` — same as `lore history`.
- `lore revision info [revision]` — get info about a revision. `--delta` (delta info), `--metadata` (file metadata info).
- `lore revision commit <MESSAGE>` — same as `lore commit`.
- `lore revision amend <MESSAGE>` — amend the latest commit's message. `--stats`.
- `lore revision diff <revision_source>` — diff two revisions. `--target <revision_target>` (default: current revision), `--path <PATH>`, `--targets <file>`.
- `lore revision sync [revision]` — same as `lore sync`.
- `lore revision restore [MESSAGE]` — restore the current revision as the latest revision.
- `lore revision bisect --start <start_revision> --end <end_revision>` — binary search for the change introduced between start (exclusive) and end (inclusive).
- `lore revision find number <NUMBER>` — find a revision by number.
- `lore revision find metadata <key> [value]` — find a revision by metadata.
- `lore revision metadata get` / `set` / `clear` — manage metadata of a revision (set/clear operate on the staged revision).

### `lore revision cherry-pick <revision>` — cherry-pick onto the synced revision

```
lore revision cherry-pick [OPTIONS] <revision>
lore revision cherry-pick [OPTIONS] [revision] <COMMAND>
```

- `--message <MESSAGE>` — override the auto-commit message when no conflicts arise.
- `--no-commit` — disable auto-commit even with no conflicts.
- Subcommands: `resolve [paths]` (`mine` = my changes, `theirs` = incoming changes; `--targets <file>`), `unresolve`, `restart`, `abort`.

### `lore revision revert <revision>` — revert a revision from the synced revision

Same shape and subcommands as `cherry-pick` (`resolve`/`unresolve`/`restart`/`abort`), with `--message` and `--no-commit`.

## `lore sync [revision]` — synchronize to a repository state

Alias for `lore revision sync`. `[revision]` is a (possibly partial) hash signature on **any** branch — if it's on a different branch, the current branch is updated accordingly.

```
lore sync [OPTIONS] [revision]
```

- `--forward-changes` — fast-forward any local changes if syncing to a local revision.
- `--reset` — reset any local modified files to match the incoming revision.
- `--root-file <path>` — root files for dependency-based selective sync.
- `--dependency-tag <tag>` — tags to filter dependencies by during dependency-based sync.
- `--dependency-recursive` — follow transitive dependencies recursively.
- `--dependency-depth-limit <depth>` — maximum dependency traversal depth (0 = unlimited) [default: 0].

---

# `lore file` — file commands

Beyond the staging/diff aliases (`stage`, `unstage`, `reset`, `dirty`, `diff` mirror the top-level forms), the `file` group adds:

- `lore file info <paths>` — get info about a file or directory. `--revision <revision>`, `--local` (calculate local filesystem size/hash under the current filter), `--filtered` (repository size under the current filter), `--targets <file>`.
- `lore file history <PATH> [LENGTH]` — list revisions of a file. `--revision <revision>`, `--branch <branch>`, `--depth <depth>` (revisions to search initially), `--oneline`.
- `lore file hash [paths]...` — hash a local file. `--targets <file>`.
- `lore file write --output <OUTPUT>` — write data to a destination. Source is one of `--address <ADDRESS>` (a blob), `--path <PATH>`, or `--revision <REVISION>`.
- `lore file obliterate <--address <ADDRESS>|--path <PATH>>` — obliterate a file or fragment.
- `lore file metadata get` / `set` / `clear` — manage metadata of a file or directory (set/clear operate on a staged file).
- `lore file dependency add <SOURCE> [dependencies]...` — add dependency edges from a source file to dependency files. `--tag <tag>...`, `--force` (skip cycle detection).
- `lore file dependency remove` — remove dependency edges.
- `lore file dependency list [paths]...` — list dependencies (or dependents) for files. `--reverse` (list dependents), `--recursive`, `--tag <tag>...`, `--depth <limit>` (0 = unlimited), `--revision <revision>`.

---

# Remote & auth

## `lore push [branch]` — push commits to remote

Alias for `lore branch push`. Pushes the current branch if none is named. Online operation; converges local and remote via compare-and-swap.

- `--fast-forward-merge` — allow the server to fast-forward merge if the target branch head has moved.

## `lore login [remote-url]` — authenticate the CLI

Alias for `lore auth login`. With no flags, opens a browser for interactive login.

```
lore login [OPTIONS] [remote-url]
```

- `--token-type <TOKEN_TYPE>` — token type for non-interactive login (e.g. `api-key`, `eg1`, `lore`).
- `--token <TOKEN>` — token value for non-interactive login (requires `--token-type`).
- `--auth-url <AUTH_URL>` — auth service URL with scheme (e.g. `ucs-auth://auth.example.com`). Required when logging in with `--token` outside a repository without a remote-url.
- `--no-browser` — avoid opening a browser to login.

## `lore auth` — authentication commands

Subcommands: `login`, `info`, `list`, `logout`, `clear`.

- `lore auth login [remote-url]` — same as `lore login`.
- `lore auth info [user-id]...` — display identity information for the current user or specified user IDs. `--with-token` includes cached tokens.
- `lore auth list` — list all stored authentication identities. `--with-token` includes cached tokens.
- `lore auth logout` — remove stored authentication/authorization tokens. `--auth-url <auth-url>` (default: current repo's auth URL), `--resource <resource>` (remove a specific authorization, e.g. `urc-{id}`), `--user-id <user-id>` (omit to remove all identities).
- `lore auth clear` — clear all stored authentication data.

---

# Advanced

## `lore link` — link commands

Links pin another repository's subtree into this repository (versioned dependencies).

- `lore link add <link_path> <link_url> <source_path>` — link in `<source_path>` from `<link_url>` at `<link_path>`. `--pin <pin>` (branch or specific revision to pin to; default: latest on the main branch), `--disable-branching` (disable automatic branch creation in the linked repo).
- `lore link remove <link_path>` — remove the link at the given point.
- `lore link update <link_path>` — update the link to a new pin. `--pin <pin>` (default: latest on the current branch).
- `lore link list` — list all links. `--staged` shows only links with staged changes.

## `lore layer` — layer commands

Layers overlay another repository's tree at a mount path (local overlays).

- `lore layer add <path> <repository> <path>` — add a layer: first `<path>` is the mount point in the current repo, `<repository>` is the layer repo (ID or name), second `<path>` is the start path in the layer repo. `--metadata <metadata>` is a metadata key for matching revisions.
- `lore layer remove <path> [repository]` — remove a layer at `<path>`. `[repository]` is optional when the path matches a single layer, required to disambiguate otherwise. `--purge` also deletes untracked files and all directories inside the layer mount.
- `lore layer list` — list repository layers.

## `lore lock` — lock file

Subcommands operate on file locks, typically scoped to a branch.

- `lore lock acquire <paths|--branch <branch>>` — acquire a lock on file(s). `--branch <branch>` where the lock is to be acquired.
- `lore lock release [paths]...` — release lock(s). `--branch <branch>`, `--owner <owner>`.
- `lore lock status [paths]...` — get lock status on file(s). `--branch <branch>`.
- `lore lock query` — query lock status. `--branch <branch-name>`, `--owner <owner-id>`, `--path <path>`.

## `lore service` — manage the repository in a service process

- `lore service run` — run this process as the service.
- `lore service start` — start a service for a repository.
- `lore service stop [all]` — stop the service. Positional `[all]` (`true`/`false`) stops servicing all repositories.

## `lore shared-store` — manage the shared store

- `lore shared-store create <remote-url>` — create a shared store backed by `<remote-url>`. `--path <path>` (where to create it), `--make-default <true|false>` (set as default in the global config; defaults to true).
- `lore shared-store info` — show shared-store info.
- `lore shared-store set-use-automatically <enabled>` — set whether to automatically use the shared store (`true`/`false`).

## `lore notification` — notifications

- `lore notification subscribe [seconds]` — subscribe to events on the given repository for an optional number of seconds.

## `lore logfile` — logfile commands

- `lore logfile info` — show logfile info.

## `lore completions <shell> [path]` — generate terminal autocompletions

`<shell>` is one of `bash`, `elvish`, `fish`, `powershell`, `zsh`. `[path]` is an optional directory to write the script to.

---

## Notes & non-obvious behaviors

- **Commit/merge-into messages are positional**, never `-m`: `lore commit '<message>'`, `lore branch merge into <branch> '<message>'`.
- **`--identity` is required for commit/push** on a fresh install (no default identity until set in `.lore/config.toml`).
- **`repository create` takes a positional `<url>`** (e.g. `lore://local/name`), not a path argument — the on-disk location is the cwd or `--repository <path>`.
- **Directory staging needs prior dirty marks or `--scan`.** `lore stage <dir>` stages only already-dirty files; `lore stage --scan <dir>` walks the filesystem. Single-file `lore stage <file>` always checks the filesystem regardless of dirty flags.
- **`status` does not scan by default** — pass `--scan` to reconcile from disk, or mark files with `lore dirty` first.
- **Many verbs are aliases.** `lore commit`/`revision commit`, `lore stage`/`file stage`, `lore status`/`repository status`, `lore push`/`branch push`, `lore sync`/`revision sync`, `lore login`/`auth login` are the same operation; use whichever reads clearer.
- **Offline vs online.** `create`, `stage`, `commit`, local `diff`/`history`/`branch` work offline; `clone`, `push`, `sync`, and on-demand hydration need a remote. Pass `--offline` for local-only work to avoid stalling on network access.
