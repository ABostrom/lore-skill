# Lore Python SDK

The Python binding for Lore is the `lore-vcs` package on PyPI. It exposes the high-level fluent `Lore` class under `from lore import Lore`, and a low-level FFI wrapper under `lore.native` for advanced use.

Before reading further:

- **Shared model** (the `op(globals, args).callback().wait()` lifecycle, globals vs op-args, the event/callback system, logging, errors, shutdown) → `reference/sdk/model.md`. This page is the Python-specific layer on top of that model.
- **Install, CLI setup, build-from-source, and authentication** → `reference/setup.md`.

> **Verified against `lore-vcs` @ 4f90b7f / liblore 0.8.3+201 on 2026-06-18.**

---

## Install

**Stable release from PyPI:**

```shell
pip install lore-vcs
```

Or with `uv`:

```shell
uv pip install lore-vcs
```

The package ships pre-built wheels that bundle `liblore`. If you are building from source (to develop the SDK alongside the Lore C/Rust core), set `LORE_BUILD_PATH` to the `liblore` install directory and run the binding generator before the editable install — see `reference/setup.md` for details.

---

## Imports

```python
from lore import Lore                              # high-level fluent API
from lore.types import LoreLogConfig               # log configuration
from lore.types.args import (                      # argument classes
    LoreGlobalArgs,
    LoreRepositoryCreateArgs,
    LoreFileStageArgs,
    LoreRevisionCommitArgs,
    LoreBranchPushArgs,
    LoreRepositoryCloneArgs,
    LoreRepositoryStatusArgs,
)
from lore.types.enums import LoreEventTag, LoreLogLevel   # enums
from lore.types.events import LoreEventFFI                # event type in callbacks
```

---

## Worked example — offline workflow

The script below is a self-contained, runnable offline example adapted from `examples/example.py` in the SDK repository. It creates a local repository, stages two files, and commits a revision. No network access occurs.

```python
"""
Offline Lore workflow: create → stage → commit.
Adapted from examples/example.py (lore-vcs @ 4f90b7f).
"""

import uuid

from lore import Lore
from lore.types import LoreLogConfig
from lore.types.args import (
    LoreFileStageArgs,
    LoreGlobalArgs,
    LoreRepositoryCreateArgs,
    LoreRevisionCommitArgs,
)
from lore.types.enums import LoreEventTag, LoreLogLevel
from lore.types.events import LoreEventFFI


def logger(lore_event: LoreEventFFI, _user_context):
    """Global log event handler — route all LOG events here."""
    event = lore_event.get_data()
    if event.level > LoreLogLevel.DEBUG:
        print(event.message)


def event_handler(lore_event: LoreEventFFI, _user_context):
    """Per-operation callback — no-op in this example."""
    _ = lore_event


def verify_result(operation_name: str, result: int):
    if result != 0:
        print(f"Lore {operation_name} failed.")
        exit(1)
    print(f"Lore {operation_name} success.")


# --- Configuration ---
LOG_FILE_PATH = "./LoreRepositories"
REPOSITORY_NAME = "EpicRepo" + str(uuid.uuid4())
REPOSITORY_URL = REPOSITORY_NAME                         # offline: URL is just the name
REPOSITORY_PATH = f"./LoreRepositories/{REPOSITORY_NAME}"
PATHS = [
    f"./LoreRepositories/{REPOSITORY_NAME}/file.txt",
    f"./LoreRepositories/{REPOSITORY_NAME}/log.txt",
]

# LoreGlobalArgs is built once and reused for all operations on this repo.
GLOBALS = LoreGlobalArgs(repository_path=REPOSITORY_PATH, offline=True)

# --- 1. Configure logging (must be first) ---
result = Lore.log_configure(LoreLogConfig(file=True, file_path=LOG_FILE_PATH))
verify_result("LogConfigure", result)

# --- 2. Register a process-wide log handler (optional but recommended) ---
Lore.global_callback(LoreEventTag.LOG, logger)

# --- 3. Create repository ---
args = LoreRepositoryCreateArgs(repository_url=REPOSITORY_URL)
result = Lore.repository_create(GLOBALS, args).callback(event_handler).wait()
verify_result("Repo Create", result)

# --- 4. Write files into the repository working tree ---
for path in PATHS:
    with open(path, "w", encoding="utf8") as f:
        f.write("Lorem ipsum dolor sit amet, consectetur adipiscing elit")

# --- 5. Stage files ---
args = LoreFileStageArgs(paths=PATHS)
result = Lore.file_stage(GLOBALS, args).callback(event_handler).wait()
verify_result("File Stage", result)

# --- 6. Commit a revision ---
args = LoreRevisionCommitArgs(message="Initial commit")
result = Lore.revision_commit(GLOBALS, args).callback(event_handler).wait()
verify_result("Revision Commit", result)

# --- 7. Shutdown (must be last — releases the native runtime) ---
result = Lore.shutdown()
verify_result("Shutdown", result)
```

Key points:

- `LoreGlobalArgs(offline=True)` keeps all work local. No remote URL is needed.
- `Lore.log_configure(...)` is always called before any other operation.
- `Lore.global_callback(LoreEventTag.LOG, logger)` routes all log events from every subsequent operation to a single handler, regardless of which operation emits them. Register it right after `log_configure`.
- Each operation follows the same shape: `Lore.<op>(globals, args).callback(handler).wait()`. The result is an integer — `0` for success, non-zero for failure.
- `Lore.shutdown()` must be the last call; skipping it leaks the native runtime.
- The commit message is the `message=` field on `LoreRevisionCommitArgs`. There is no `-m` shorthand.

---

## Online variant — push and clone

To push to a remote and clone it back, run the example with a remote URL as the first CLI argument (e.g. `python example.py lore://localhost`). The push and clone operations are conditionally added after the commit:

```python
import sys

REMOTE_URL = sys.argv[1] if len(sys.argv) > 1 else None
ONLINE = REMOTE_URL is not None

REPOSITORY_URL = f"{REMOTE_URL}/{REPOSITORY_NAME}" if ONLINE else REPOSITORY_NAME
GLOBALS = LoreGlobalArgs(repository_path=REPOSITORY_PATH, offline=not ONLINE)

# ... log_configure, global_callback, repository_create, file_stage, revision_commit ...

if ONLINE:
    # Push the committed revision to the remote
    args = LoreBranchPushArgs()
    result = Lore.branch_push(GLOBALS, args).callback(event_handler).wait()
    verify_result("Branch Push", result)

    # Clone the repository into a separate local path
    globals_clone = LoreGlobalArgs(repository_path=REPOSITORY_PATH + "_clone")
    args = LoreRepositoryCloneArgs(repository_url=REPOSITORY_URL)
    result = Lore.repository_clone(globals_clone, args).callback(event_handler).wait()
    verify_result("Repository Clone", result)

result = Lore.shutdown()
verify_result("Shutdown", result)
```

Notes on online mode:

- `offline=not ONLINE` in `LoreGlobalArgs` is the switch: `True` for local-only, `False` to allow network operations.
- `LoreBranchPushArgs()` takes no required arguments for a default push. The `branch` field (a `LoreString`) may be set to target a specific branch name.
- `LoreRepositoryCloneArgs(repository_url=...)` receives the same URL used for `repository_create`. The clone gets its own `LoreGlobalArgs` with a different `repository_path`.
- Authentication is not handled by the SDK example. If the remote requires auth, run `lore auth` from the CLI before invoking your script, or use `Lore.auth_login_interactive` / `Lore.auth_login_with_token` — see `reference/sdk/model.md` §7 for those operation signatures.
- On WSL, set the environment variable `ON_WINDOWS_LINUX_SUBSYSTEM=True` to prevent the browser-open failure that occurs during interactive authentication.

---

## The native / FFI layer

`lore.native` exposes the same operations as direct Python functions wrapping the C ABI, rather than as methods on the fluent `Lore` class. The workflow, argument classes, and result semantics are identical — the difference is that each call takes an explicit `LoreEventCallbackConfig` instead of `.callback(fn).wait()`.

```python
from lore.native import (
    lore_log_configure,
    lore_repository_create,
    lore_file_stage,
    lore_revision_commit,
    lore_branch_push,
    lore_repository_clone,
    lore_shutdown,
)
from lore.types import LoreEventCallbackConfig, LoreLogConfig
from lore.types.enums import LoreLogLevel
from lore.types.events import LoreEventFFI, LoreLogEventDataFFI

def event_handler(lore_event: LoreEventFFI, _user_context):
    event = lore_event.get_data()
    if isinstance(event, LoreLogEventDataFFI):
        if event.level > LoreLogLevel.DEBUG:
            print(event.message)

CALLBACK_CONFIG = LoreEventCallbackConfig(func=event_handler)

result = lore_log_configure(LOG_CONFIG)
result = lore_repository_create(GLOBALS, args, CALLBACK_CONFIG)
result = lore_file_stage(GLOBALS, args, CALLBACK_CONFIG)
result = lore_revision_commit(GLOBALS, args, CALLBACK_CONFIG)
result = lore_shutdown()
```

Use `lore.native` only when you need to call an operation the high-level API genuinely does not expose, or when you are working in a context where the fluent builder pattern is impractical. For all ordinary use, the `Lore.*` methods on the high-level API are preferred.

---

## Callback handler signature

Every per-operation callback and `global_callback` handler must accept exactly two positional arguments:

```python
def handler(lore_event: LoreEventFFI, _user_context) -> None:
    tag = lore_event.tag          # LoreEventTag member
    data = lore_event.get_data()  # payload; type depends on tag
```

`lore_event.tag` is a `LoreEventTag` enum value. The common lifecycle tags (`PROGRESS`, `ERROR`, `COMPLETE`, `METADATA`, `LOG`, `END`) are emitted by most operations; hundreds of operation-specific tags (e.g. `FILE_STAGE_FILE`, `REVISION_COMMIT_REVISION`, `REPOSITORY_STATUS_FILE`) carry per-step payloads. See `reference/sdk/model.md` §4 for the full tag table.

For `LoreEventTag.LOG` events, `lore_event.get_data()` returns an object with `level` (`LoreLogLevel`) and `message` (str) attributes. The example's `logger` function filters below `DEBUG` to reduce noise — set the threshold to suit your verbosity needs.

---

## Arg class reference (Python)

Argument class names follow the pattern `Lore<Op>Args` where `<Op>` is the PascalCase operation name. All fields are keyword arguments to the constructor. Verified fields for the most common classes:

| Class | Fields |
|---|---|
| `LoreGlobalArgs` | `repository_path`, `offline` |
| `LoreRepositoryCreateArgs` | `repository_url`, `description`, `id`, `shared_store_path` |
| `LoreRepositoryCloneArgs` | `repository_url`, `revision`, `view`, `layer`, `layer_metadata`, `prefetch`, `shared_store_path`, `root_files`, `dependency_tags` |
| `LoreFileStageArgs` | `paths` (list of path strings) |
| `LoreRevisionCommitArgs` | `message`, `link`, `link_paths`, `link_messages`, `layer`, `layer_paths`, `layer_messages` |
| `LoreBranchPushArgs` | `branch` |
| `LoreRepositoryStatusArgs` | `paths` |

<!-- UNVERIFIED: LoreGlobalArgs may expose additional fields mirroring CLI globals (--remote, --local, --identity, --max-connections); only repository_path and offline are confirmed in the introspected surface. -->

The full args class list (120 classes) is in `reference/sdk/model.md` §7 and in the introspected `lore.types.args` module.

---

## Minimal status query

The README's minimal example, reproduced here for quick reference:

```python
from lore import Lore
from lore.types import LoreLogConfig
from lore.types.args import LoreGlobalArgs, LoreRepositoryStatusArgs
from lore.types.enums import LoreEventTag, LoreLogLevel
from lore.types.events import LoreEventFFI

Lore.log_configure(
    LoreLogConfig(file=True, file_path="/path/to/log/directory", level=LoreLogLevel.DEBUG)
)

global_args = LoreGlobalArgs(repository_path="/path/to/local/repository")
status_args = LoreRepositoryStatusArgs(staged=True, scan=True)


def on_event(lore_event: LoreEventFFI, _user_context: int):
    if lore_event.tag == LoreEventTag.REPOSITORY_STATUS_FILE:
        print(lore_event.get_data())


Lore.repository_status(global_args, status_args).callback(on_event).wait()
```

<!-- UNVERIFIED: LoreRepositoryStatusArgs fields staged and scan — present in the README example but not in the introspected _paths field list for that class. -->

---

## See also

- `reference/sdk/model.md` — shared model: all lifecycle rules, the full event-tag table, error handling with `LoreErrorCode`, the operation catalog.
- `reference/setup.md` — install the CLI, build `liblore` from source, configure `LORE_BUILD_PATH`, authentication.
- `reference/cli.md` — CLI command and flag reference.
- `reference/troubleshooting.md` — diagnosing CLI and SDK failures.
