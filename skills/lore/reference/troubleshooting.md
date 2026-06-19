# Lore Troubleshooting

Symptom-keyed. Find your error or symptom below. Each entry: *Symptom* → *Likely cause* → *Resolution*. For a deeper look at any failure, see "How to get more detail" at the bottom.

---

## CLI failures

### `[Error] No commit identity configured; pass --identity or set identity in .lore/config.toml` / exit code 1

- **Symptom:** `lore commit '<message>'` prints the error above and exits 1. Staged files are intact; nothing was committed.
- **Cause:** A fresh Lore install has no default commit identity. Unlike Git, Lore does not read `$GIT_AUTHOR_NAME` or system user info as a fallback.
- **Fix (per-commit):** Pass `--identity <name>` explicitly:
  ```
  lore commit '<message>' --identity <your-name>
  ```
- **Fix (persistent):** Add a top-level `identity` key to `.lore/config.toml` in the repository root so it applies to every subsequent commit without needing the flag:
  ```toml
  identity = "your-name"
  ```
  After adding this, `lore commit '<message>'` succeeds without `--identity`.
- **Note:** The error string above is the real output captured from Lore 0.8.3+201.

---

### `lore: command not found` (or `'lore' is not recognized as an internal or external command`)

- **Symptom:** Any `lore` invocation fails immediately before printing any Lore output.
- **Cause:** The `lore` binary is not on `PATH`. The CLI is not part of system package managers; it must be installed from the GitHub release and placed on `PATH` manually.
- **Fix:**
  1. Download the correct release asset for your platform from `https://github.com/EpicGames/lore/releases` (e.g. `lore-v0.8.3-x86_64-unknown-linux-gnu.tar.gz` for Linux x86_64, `lore-v0.8.3-x86_64-pc-windows-msvc.zip` for Windows x64, or the `.msi` installer for Windows).
  2. Extract the binary and place it in a directory on `PATH` (e.g. `/usr/local/bin` on Linux/macOS, any directory in `$env:PATH` on Windows).
  3. Verify: `lore --version` → should print `lore 0.8.3+...`.
  4. For full install instructions see `reference/setup.md`.

---

### Commands fail with "not a repository" or similar — missing `.lore/` directory

- **Symptom:** `lore status`, `lore stage`, `lore commit`, or other subcommands fail with an error indicating the current directory is not a Lore repository. <!-- UNVERIFIED: exact "not a repository" error string not captured -->
- **Cause:** The working directory (or the path passed to `--repository`) does not contain a `.lore/` directory. Lore stores all repository metadata there.
- **Fix:**
  - If you want a new local repository: `lore repository create <url> --repository <path> --offline` (e.g. `lore repository create lore://local/myrepo --repository /path/to/myrepo --offline`).
  - If you want to work with an existing remote repository: `lore clone <url> [path]`.
  - If you are already inside a repo, make sure you are running from the right directory or passing `--repository <correct-path>`.
- **Check:** `ls -a <path>` (or `Get-ChildItem -Force <path>`) — a `.lore/` entry must be present.

---

### Offline command fails because it tries to reach the network (or online command run with `--offline`)

- **Symptom (online op run offline):** An operation like `lore push`, `lore clone`, or `lore sync` is invoked with `--offline` and fails or does nothing. Lore never makes network calls in offline mode — it declines rather than reaching out.
- **Symptom (offline op needs no network but user forgot `--offline`):** A command like `lore commit` stalls waiting for a server that isn't there, or errors with a connection failure when no remote is configured. <!-- UNVERIFIED: exact stall/connection error string not captured -->
- **Cause:** The `--offline` global flag is mutually exclusive with operations that require a remote (`push`, `clone`, `sync`, on-demand hydration). Conversely, omitting `--offline` when there's no reachable remote causes network timeout.
- **Fix:**
  - Local-only work (create, stage, commit, branch, diff against local data): always pass `--offline`. No network is needed or attempted.
  - Remote work (push, clone, sync): omit `--offline` and ensure the remote is reachable and you are authenticated (see "push/clone fail without auth" below).
  - Rule of thumb: know before acting whether the operation is local or remote; see `reference/concepts.md` §Offline vs online mode.

---

### `lore push` or `lore clone` fails — authentication error

- **Symptom:** `lore push` or `lore clone` fails with an authentication or authorization error immediately or after a handshake. <!-- UNVERIFIED: exact auth error string not captured -->
- **Cause:** The CLI has no stored credential for the remote. Lore requires an explicit login step; it does not fall back to anonymous access.
- **Fix:**
  1. Authenticate: `lore login <remote-url>` (interactive browser flow) or `lore auth` to inspect existing tokens (`lore auth list`).
  2. Retry the push or clone.
- **Related:** On WSL, the browser-based auth flow requires `ON_WINDOWS_LINUX_SUBSYSTEM=True` in the environment before running the login; otherwise the browser may fail to open.

---

### Non-zero exit codes — what they mean

Lore exits `0` on success and a non-zero code on any failure. Key codes observed in practice:

| Exit code | Meaning |
|---|---|
| `0` | Success |
| `1` | General failure (missing identity, staged-but-not-committed, bad args, etc.) |

Other non-zero codes may indicate network errors, permission errors, or corrupted state. In every case, the verbatim error message printed to stderr is the authoritative description — capture it and report it. Do not interpret a non-zero exit as a recoverable warning; treat it as a hard stop.

---

## SDK failures (Python)

### `ModuleNotFoundError: No module named 'lore'` (or `ImportError` on `from lore import Lore`)

- **Symptom:** `import lore` or `from lore import Lore` raises `ModuleNotFoundError` or `ImportError`.
- **Cause:** The `lore-vcs` package is not installed in the active Python environment, or the package was installed but its generated sub-packages (`lore.types`, `lore.include`, `lore.lib`) do not exist yet.
- **Fix (stable release):** Install from PyPI into your active environment:
  ```
  pip install lore-vcs
  ```
  Then verify: `python -c "from lore import Lore; print('ok')"`.
- **Fix (development/editable install):** The packages `lore.types`, `lore.include`, and `lore.lib` are generated — they are not checked in. You must run the binding generators before an editable install will work:
  ```
  uv run --no-project python find_lorelib.py
  uv run --no-project python generator/generate.py
  uv pip install -e .
  ```
  Skipping the generators and running `uv pip install -e .` first fails with `error: package directory 'lore/types' does not exist`.

---

### SDK build fails — `LORE_BUILD_PATH` unset or wrong

- **Symptom:** Running `find_lorelib.py` or `generator/generate.py` fails, or the build step produces an error about not finding `liblore`. <!-- UNVERIFIED: exact build-step error string not captured -->
- **Cause:** `LORE_BUILD_PATH` is not set, or it points at a path that does not contain the compiled Lore C library (`liblore`). The Python SDK must locate the native library at generation time.
- **Fix (Option A — built from source):**
  1. Build Lore: `cargo build --release` from the Lore repository root.
  2. Set: `export LORE_BUILD_PATH="/<path-to>/lore/target/release"` (Linux/macOS) or `$env:LORE_BUILD_PATH = "<path>\lore\target\release"` (PowerShell).
- **Fix (Option B — pre-built library):**
  1. Download the `liblore-v0.8.3-<platform>.tar.gz` asset from the GitHub release page and extract it.
  2. Set `LORE_BUILD_PATH` to the directory containing the extracted header and binaries.
- **After setting the variable:** re-run the generators (`find_lorelib.py` then `generator/generate.py`), then reinstall the editable package.

---

### Native runtime leaks or the process hangs on exit — `Lore.shutdown()` not called

- **Symptom:** The Python process hangs after all SDK work is complete, never exits cleanly, or accumulates resource leaks across repeated SDK sessions.
- **Cause:** `Lore.shutdown()` was not called. Every SDK session allocates a native runtime; `shutdown()` tears it down. Omitting it leaks the runtime and may prevent the process from exiting.
- **Fix:** Always end every SDK session with `Lore.shutdown()`:
  ```python
  # ... all Lore operations ...
  Lore.shutdown()   # must be last
  ```
  Pair this with `Lore.log_configure(...)` as the first call in every session.

---

### Events never arrive — no `.wait()` call, or no callback registered

- **Symptom:** An SDK operation appears to do nothing: no callback fires, no result is returned, the operation seems to complete instantly without effect.
- **Cause 1 — missing `.wait()`:** `Lore.<op>(g, a).callback(handler)` returns an operation object; the operation is asynchronous and does not run until `.wait()` is called. Without `.wait()`, the callback is registered but the operation never executes.
- **Cause 2 — missing `.callback()`:** Calling `Lore.<op>(g, a).wait()` without `.callback(handler)` means events are dispatched to nowhere. The operation runs, but no handler sees the events.
- **Fix:** Always chain all three: operation → callback → wait:
  ```python
  result = Lore.repository_status(g, a).callback(on_event).wait()
  ```
  For process-wide log events, register a global handler before any operations:
  ```python
  Lore.global_callback(LoreEventTag.LOG, log_handler)
  ```

---

## How to get more detail

### CLI: `--log-level` / `-d` / `--debug`

Pass a log-level global flag before the subcommand to increase verbosity:

```
lore --log-level debug <command> [args]
lore -d <command> [args]
```

Higher verbosity emits internal operation traces to stderr — useful for diagnosing network failures, auth handshakes, or unexpected exit codes. The `--log-level` flag accepts level names; `-d`/`--debug` is shorthand for debug-level output. Run `lore --help` to confirm the exact accepted values for your installed version.

### SDK: `LoreLogConfig` + `LoreLogLevel.DEBUG`

Configure logging as the very first SDK call:

```python
from lore import Lore
from lore.types import LoreLogConfig
from lore.types.enums import LoreLogLevel

Lore.log_configure(
    LoreLogConfig(
        file=True,
        file_path="/path/to/log/directory",
        level=LoreLogLevel.DEBUG
    )
)
```

This writes structured debug output to a file. Combine with a `global_callback` on `LoreEventTag.LOG` to surface log events in-process as well. Log levels run `NONE`(0), `TRACE`(1), `DEBUG`(2), `INFO`(3), `WARN`(4), `ERROR`(5) — lower values capture more (`TRACE` is most verbose, `DEBUG` close behind; `NONE` disables logging). See `reference/sdk/model.md` §5 for the full table. Always call `log_configure` before any other `Lore.*` call — configuring it after operations have started may miss early events.

---

## Symptom → first diagnostic quick map

| Symptom | First diagnostic |
|---|---|
| Any `lore` invocation fails immediately | `lore --version` — confirms the binary is on PATH |
| Repo-shaped failure | Check `.lore/` exists in the target directory |
| Commit fails | Check for `--identity` flag or a top-level `identity` in `.lore/config.toml` |
| Push/clone fails | `lore auth list` — confirms a stored credential exists |
| Offline op stalls or errors on network | Confirm `--offline` is passed; confirm the operation supports offline mode |
| SDK import fails | `pip show lore-vcs`; check `lore/types/` directory exists (run generators if not) |
| SDK build fails | Check `LORE_BUILD_PATH` is set and points at a directory containing `liblore` |
| Process hangs at exit | Confirm `Lore.shutdown()` is the last SDK call |
| Callback never fires | Confirm the chain is `Lore.<op>(g, a).callback(fn).wait()` |
| Need more detail on any failure | CLI: `lore --log-level debug <cmd>`; SDK: `LoreLogConfig(level=LoreLogLevel.DEBUG)` |
