# Lore SDK — the universal model

This is the shared mental model behind **all four** Lore SDKs (Python `lore-vcs`, JavaScript `lore-js`, C# `lore-dotnet`, Go `lore-go`). They are thin language bindings over **one C ABI** exported by `liblore`, so the shapes, names, lifecycle, events, and errors described here are identical everywhere — only surface syntax (casing, packaging, memory handling) differs per language. Symbol names below are the Python form (introspected from `lore-vcs` against Lore 0.8.3); other languages rename mechanically (`Lore.repository_create` → `Lore.RepositoryCreate`, `LoreEventTag.LOG` → `LoreEventTag_LOG`, etc.). Per-language syntax and a runnable worked example live in `reference/sdk/python.md`, `reference/sdk/javascript.md`, `reference/sdk/dotnet.md`, and `reference/sdk/go.md`.

> **Verified against `lore-vcs` introspected from liblore 0.8.3+201 on 2026-06-18.** SDK operation names are **not** the CLI verb names — `lore commit` is the operation `revision_commit`, `lore stage` is `file_stage`. Never map a CLI verb to a method by guessing.

## 1. The shape of every operation

Every operation has the same call shape: a static method on `Lore`, taking **global args** then **operation args**, returning a builder you attach a callback to and `wait()` on.

```python
result = Lore.<op>(global_args, op_args).callback(handler).wait()
```

- `Lore.<op>(...)` — one of 115 operation methods (see the catalog in §7).
- `global_args` — a `LoreGlobalArgs` instance (where is the repo, am I offline). Shared across calls.
- `op_args` — the per-operation `Lore<Op>Args` instance carrying that operation's inputs.
- `.callback(handler)` — registers a per-operation event handler (optional but usual).
- `.wait()` — blocks until the operation finishes and returns its result.

Two methods break this shape because they configure the process, not a repository: `Lore.log_configure(LoreLogConfig(...))`, `Lore.global_callback(tag, fn)`, and `Lore.shutdown()` are called directly without the `(globals, args).callback().wait()` chain.

## 2. Global args vs operation args

Every repository operation takes **two** argument objects. Don't mix their fields.

**`LoreGlobalArgs`** — the same things the CLI sets with its pre-command global flags (`--repository`, `--offline`, `--remote`, `--local`, `--identity`, `--max-connections`, …). The two verified, load-bearing Python fields are:

- `repository_path` — the repository this call operates on.
- `offline` (bool) — `True` does all work against the local store and never makes network round-trips or lazy-fetches; `False`/omitted allows remote access for clone/push/sync/hydration.

```python
g = LoreGlobalArgs(repository_path="/work/game", offline=True)
```

<!-- UNVERIFIED: LoreGlobalArgs may expose further connection-limit/identity fields mirroring the CLI globals; only repository_path and offline are confirmed in the introspected surface. -->

**`Lore<Op>Args`** — one class per operation (120 of them), carrying that operation's inputs. The class name always matches the method (`file_stage` → `LoreFileStageArgs`). Verified examples and their fields:

| Operation args | Fields (verified) |
|---|---|
| `LoreRepositoryCreateArgs` | `repository_url`, `description`, `id`, `shared_store_path` |
| `LoreRepositoryCloneArgs` | `repository_url`, `revision`, `view`, `layer`, `layer_metadata`, `prefetch`, `shared_store_path`, `root_files`, `dependency_tags` |
| `LoreFileStageArgs` | `paths` (list of paths to stage) |
| `LoreRevisionCommitArgs` | `message`, `link`, `link_paths`, `link_messages`, `layer`, `layer_paths`, `layer_messages` |
| `LoreBranchPushArgs` | `branch` |
| `LoreRepositoryStatusArgs` | `paths` |

```python
a = LoreFileStageArgs(paths=["src/main.cpp", "art/hero.png"])
Lore.file_stage(g, a).callback(handler).wait()

c = LoreRevisionCommitArgs(message="Initial commit")
Lore.revision_commit(g, c).callback(handler).wait()
```

The commit message is a **field on the args object** (`message=...`), mirroring the CLI's positional message argument — there is no `-m`-style shorthand.

## 3. Lifecycle

SDK sessions bracket their lifecycle. Skipping `shutdown()` leaks the native runtime.

```python
Lore.log_configure(LoreLogConfig(file=True, file_path=LOG))   # 1. first — configure logging
Lore.global_callback(LoreEventTag.LOG, logger)                # 2. optional — process-wide handler(s)
g = LoreGlobalArgs(repository_path=PATH, offline=True)        #    build globals once, reuse
Lore.repository_create(g, LoreRepositoryCreateArgs(...)) \
    .callback(handler).wait()                                 # 3. operations, each (g, args).callback().wait()
Lore.file_stage(g, LoreFileStageArgs(paths=PATHS)).callback(handler).wait()
Lore.revision_commit(g, LoreRevisionCommitArgs(message="...")).callback(handler).wait()
# ... branch_push / repository_clone etc. when online ...
Lore.shutdown()                                               # 4. last — tear down the runtime
```

1. **`log_configure(LoreLogConfig(...))` first** — establishes logging before any work.
2. **`global_callback(tag, fn)` (optional)** — register process-wide handlers, e.g. for `LoreEventTag.LOG`.
3. **Operations** — any of the 115, each in the `(globals, args).callback().wait()` shape.
4. **`shutdown()` last** — releases the native runtime.

Build `LoreGlobalArgs` once and reuse it across operations on the same repository.

## 4. Event / callback model

Operations are asynchronous and **stream typed events** as they run. You attach a handler, then `wait()` for completion.

**Event tags.** Every event carries a `LoreEventTag`. The first handful are lifecycle tags emitted by (nearly) every operation:

| Tag | Meaning |
|---|---|
| `PROGRESS` (0) | Incremental progress on a long operation |
| `ERROR` (1) | An error occurred (see §6) |
| `COMPLETE` (2) | The operation completed |
| `METADATA` (3) | Metadata payload |
| `LOG` (4) | A log line (route these to `global_callback`) |
| `END` (5) | Terminal event for the stream |

Beyond those, there are **hundreds of operation-specific tags** (the enum runs to value 212), e.g. `REPOSITORY_CREATE`, `FILE_STAGE_BEGIN` / `FILE_STAGE_PROGRESS` / `FILE_STAGE_FILE` / `FILE_STAGE_END`, `REVISION_COMMIT_BEGIN` / `REVISION_COMMIT_REVISION` / `REVISION_COMMIT_END`, `BRANCH_PUSH_FRAGMENT_PROGRESS`, `REPOSITORY_CLONE_PROGRESS`, `LOCK_FILE_ACQUIRE`, `REPOSITORY_STATUS_FILE` / `REPOSITORY_STATUS_SUMMARY`. A handler inspects `event.tag` to decide what to read.

**Reading payloads.** The handler receives an event object; switch on its tag and read the relevant payload fields off it. (In Python the event type is `LoreEventFFI` from `lore.types.events`.)

**Per-op `.callback()` vs process-wide `global_callback()`.**
- `Lore.<op>(g, a).callback(fn)` — handles events for **that one operation**. Typical for per-call progress/result handling.
- `Lore.global_callback(tag, fn)` — registers a **process-wide** handler for a tag, regardless of which operation emits it. Typical for `LoreEventTag.LOG` so all logging funnels to one place.

**`.wait()`** blocks the caller until the operation finishes and returns its result object; inspect that result for success/failure (§6).

## 5. Logging

Logging is configured once via `Lore.log_configure(LoreLogConfig(...))` before operations run. `LoreLogConfig` carries (verified across the SDKs): `file` (bool — write to a file), `file_path` (where), and `level` (a `LoreLogLevel`).

`LoreLogLevel` members (value order, increasing severity / decreasing verbosity of what is captured):

| Level | Value |
|---|---|
| `NONE` | 0 |
| `TRACE` | 1 |
| `DEBUG` | 2 |
| `INFO` | 3 |
| `WARN` | 4 |
| `ERROR` | 5 |

`NONE` (0) disables logging; `ERROR` (5) is the most restrictive. Log lines also surface as `LoreEventTag.LOG` events, which is why a `global_callback(LoreEventTag.LOG, fn)` is the idiomatic way to capture them.

```python
Lore.log_configure(LoreLogConfig(file=True, file_path="/tmp/lore.log"))
```

## 6. Errors

Operations don't raise on logical failure — they report it. Two signals:

1. **`ERROR` events** (`LoreEventTag.ERROR`) stream during the operation.
2. **The result from `.wait()`** carries a non-success status; check it after every operation (the CLI mirrors this: success exits `0`, failure non-zero — e.g. committing with no identity).

Error categories are enumerated by **`LoreErrorCode`**. Inspect the code on the error event / failed result to branch on the cause rather than string-matching messages.

<!-- UNVERIFIED: individual LoreErrorCode member names — the enum class is confirmed present but its members were not in the introspected dump. -->

Related enums present in the surface (used in payloads and metadata rather than as error signals): `LoreFileAction`, `LoreNodeType`, `LoreBranchLocation`, `LoreMetadataTag`, `LoreMetadataType`. <!-- UNVERIFIED: members of these enums were not introspected. -->

## 7. Operation catalog (common subset)

`Lore` exposes **115 operation methods**; this is the common subset. Names are the Python form — other SDKs rename mechanically (e.g. `repository_create` → `RepositoryCreate`). Each takes `(LoreGlobalArgs, Lore<Op>Args)` unless noted as a lifecycle/process method.

| Operation | Does |
|---|---|
| `repository_create` | Create a new repository |
| `repository_clone` | Clone a remote repository (online) |
| `repository_status` | Show working-tree status |
| `file_stage` | Stage files for the next commit |
| `file_unstage` | Unstage previously staged files |
| `revision_commit` | Commit staged changes as a revision |
| `revision_history` | List revision history |
| `revision_sync` | Sync the workspace to a repository state |
| `branch_create` | Create a branch |
| `branch_switch` | Switch the working tree to a branch |
| `branch_push` | Push commits on a branch to the remote (online) |
| `lock_file_acquire` | Acquire a lock on a file |
| `auth_login_interactive` | Authenticate interactively (browser flow) |
| `auth_login_with_token` | Authenticate non-interactively with a token |
| `service_start` | Start a local Lore service process |
| `service_stop` | Stop a local Lore service process |
| `log_configure` | *(lifecycle)* Configure logging — call first |
| `global_callback` | *(lifecycle)* Register a process-wide event handler |
| `shutdown` | *(lifecycle)* Tear down the native runtime — call last |

The full 115-method surface also covers branch merge/diff/protect, revision amend/revert/restore/find/diff/tree, file dirty/move/diff/hash/history/metadata/dependency, repository gc/verify/dump/config/metadata, layers, links, locks (query/release/status), notifications, shared stores, and the low-level `storage_*` operations.

## 8. Cross-language note

All four SDKs are bindings over the **same C ABI** in `liblore`, so this model — `Lore.<op>(globals, args).callback(handler).wait()`, the `log_configure`→operations→`shutdown` lifecycle, `LoreEventTag`/`LoreLogLevel`/`LoreErrorCode`, and the `LoreGlobalArgs` + `Lore<Op>Args` split — holds in Python, JavaScript, C#, and Go alike. What differs is purely surface: method/field casing (snake_case in Python/JS vs PascalCase in C#/Go), package layout, install steps, and memory handling (e.g. Go's `New*` arg constructors return cleanup functions; C# uses object initializers). For per-language install, imports, and a runnable example, see:

- `reference/sdk/python.md`
- `reference/sdk/javascript.md`
- `reference/sdk/dotnet.md`
- `reference/sdk/go.md`
