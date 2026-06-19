# Lore SDK — Go (`lore-go`)

This page is the Go-specific install guide and worked example for the Lore SDK.
The universal model — the `op(globals, args).Callback(handler).Wait()` lifecycle, global vs operation args, the event/callback system, logging, shutdown, and the full operation catalog — lives in `reference/sdk/model.md`. Read that first if you are new to the SDK.
For CLI setup and authentication see `reference/setup.md`.

> **Verified against `lore-go` @ commit `91ea1c5` on 2026-06-18.**

## Install

### 1. Get the Go module

```bash
go get github.com/EpicGames/lore-go@latest
```

### 2. Fetch the native library

The Go SDK is a binding over the Lore C library (`liblore.so` / `liblore.dylib` / `lore.dll`). Run `fetch-lore-lib` once per build to place the matching native library next to your application binary:

```bash
go run github.com/EpicGames/lore-go/cmd/fetch-lore-lib
```

Options:

| Flag | Meaning |
|---|---|
| `-o <output_dir>` | Destination directory (default: current directory) |
| `-os <target_os>` | Target OS for cross-compilation (e.g. `linux`) |
| `-arch <target_arch>` | Target arch for cross-compilation (e.g. `amd64`) |

Source priority for the download:

1. `LORE_LIB_PATH` env var — if set, copies the file at that path (also honored by the SDK at runtime).
2. Downloads from `LORE_RELEASE_BASE_URL`, falling back to the URL baked into the SDK at build time.

To automate via `go generate`, add this directive to your `main.go`:

```go
//go:generate go run github.com/EpicGames/lore-go/cmd/fetch-lore-lib
```

At runtime the SDK searches next to the compiled executable, so a `go generate`-installed library is found automatically without further configuration.

## Import paths

```go
import (
    lore "github.com/EpicGames/lore-go"
    "github.com/EpicGames/lore-go/types"
)
```

- `github.com/EpicGames/lore-go` — the high-level fluent API (`lore.LogConfigure`, `lore.RepositoryCreate`, `lore.FileStage`, `lore.RevisionCommit`, `lore.Shutdown`, etc.).
- `github.com/EpicGames/lore-go/types` — all argument structs, event types, and enums (`LoreGlobalArgs`, `LoreFileStageArgs`, `LoreEventTag_LOG`, `LoreLogLevel_DEBUG`, …).
- `github.com/EpicGames/lore-go/native` — low-level C-like FFI wrapper; use only when the high-level API genuinely does not cover the operation.

## Go surface vs the universal model

The universal model uses Python casing for symbol names. In Go, every symbol is **PascalCase**:

| Universal (Python) | Go |
|---|---|
| `Lore.repository_create(g, a)` | `lore.RepositoryCreate(&globals, &repoArgs)` |
| `Lore.file_stage(g, a)` | `lore.FileStage(&globals, &stageArgs)` |
| `Lore.revision_commit(g, a)` | `lore.RevisionCommit(&globals, &commitArgs)` |
| `Lore.branch_push(g, a)` | `lore.BranchPush(&globals, &pushArgs)` |
| `Lore.repository_clone(g, a)` | `lore.RepositoryClone(&globals, &cloneArgs)` |
| `Lore.shutdown()` | `lore.Shutdown()` |
| `.callback(fn).wait()` | `.Callback(fn).Wait()` |
| `LoreGlobalArgs` | `types.LoreGlobalArgs` (allocated via `types.NewLoreGlobalArgs`) |
| `LoreEventTag.LOG` | `types.LoreEventTag_LOG` |
| `LoreLogLevel.DEBUG` | `types.LoreLogLevel_DEBUG` |

**Go-specific: `New*` allocation helpers.** Every argument struct must be heap-allocated through its `types.New<Type>` constructor, which returns `(structValue, cleanupFunc)`. Call the cleanup function (typically via `defer`) to avoid leaking native memory:

```go
globals, cleanupGlobals := types.NewLoreGlobalArgs(types.LoreGlobalArgs{
    RepositoryPath: "/work/my-repo",
    Offline:        true,
})
defer cleanupGlobals()
```

Operations return a builder; call `.Wait()` to block until completion. `.Wait()` returns `(int32, error)` — check both:

```go
result, err := lore.RepositoryCreate(&globals, &repoArgs).Wait()
if err != nil || result != 0 {
    // handle failure
}
```

## Worked example — offline commit

This is the offline subset of `examples/fluent/fluent.go` from the lore-go repository: create a repository, write files, stage them, commit, and shut down. No network required.

```go
package main

import (
    "fmt"
    "os"
    "path/filepath"

    lore "github.com/EpicGames/lore-go"
    "github.com/EpicGames/lore-go/types"
)

const (
    REPOSITORY_PATH = "./LoreRepositories/MyRepo"
    LOG_FILE_PATH   = "./LoreRepositories"
    COMMIT_MESSAGE  = "Initial commit"
)

// globalLogHandler handles LOG events emitted by all operations.
func globalLogHandler(event *types.LoreEventFFI, userContext uint64) {
    if logEvent, ok := event.GetData().(*types.LoreLogEventDataFFI); ok {
        if logEvent.Level > types.LoreLogLevel_DEBUG {
            fmt.Println(logEvent.Message)
        }
    }
}

func main() {
    // 1. Register a process-wide log handler.
    cleanupLogHandler := lore.GlobalCallback(types.LoreEventTag_LOG, globalLogHandler)
    defer cleanupLogHandler()

    // 2. Configure logging (must come before any operations).
    logConfig, cleanupLogConfig := types.NewLoreLogConfig(types.LoreLogConfig{
        File:     true,
        FilePath: LOG_FILE_PATH,
        Level:    types.LoreLogLevel_DEBUG,
    })
    defer cleanupLogConfig()
    result, err := lore.LogConfigure(&logConfig)
    if err != nil || result != 0 {
        fmt.Fprintf(os.Stderr, "LogConfigure failed: %v\n", err)
        os.Exit(1)
    }

    // 3. Build global args once; reuse across operations on the same repository.
    globals, cleanupGlobals := types.NewLoreGlobalArgs(types.LoreGlobalArgs{
        RepositoryPath: REPOSITORY_PATH,
        Offline:        true, // no network — local store only
    })
    defer cleanupGlobals()

    // 4. Create repository.
    {
        repoArgs, cleanupRepo := types.NewLoreRepositoryCreateArgs(types.LoreRepositoryCreateArgs{
            RepositoryUrl: "MyRepo", // local URL for offline repo
        })
        defer cleanupRepo()

        result, err := lore.RepositoryCreate(&globals, &repoArgs).Wait()
        if err != nil || result != 0 {
            fmt.Fprintf(os.Stderr, "RepositoryCreate failed: %v\n", err)
            os.Exit(1)
        }
        fmt.Println("Repository created.")
    }

    // 5. Write files into the repository directory.
    for _, name := range []string{"file.txt", "log.txt"} {
        path := filepath.Join(REPOSITORY_PATH, name)
        if err := os.WriteFile(path, []byte("hello lore"), 0644); err != nil {
            fmt.Fprintf(os.Stderr, "WriteFile %s: %v\n", name, err)
            os.Exit(1)
        }
    }

    // 6. Stage the files.
    {
        paths := []string{
            filepath.Join(REPOSITORY_PATH, "file.txt"),
            filepath.Join(REPOSITORY_PATH, "log.txt"),
        }
        stageArgs, cleanupStage := types.NewLoreFileStageArgs(types.LoreFileStageArgs{
            Paths: paths,
        })
        defer cleanupStage()

        result, err := lore.FileStage(&globals, &stageArgs).Wait()
        if err != nil || result != 0 {
            fmt.Fprintf(os.Stderr, "FileStage failed: %v\n", err)
            os.Exit(1)
        }
        fmt.Println("Files staged.")
    }

    // 7. Commit the staged files.
    {
        commitArgs, cleanupCommit := types.NewLoreRevisionCommitArgs(types.LoreRevisionCommitArgs{
            Message: COMMIT_MESSAGE,
        })
        defer cleanupCommit()

        result, err := lore.RevisionCommit(&globals, &commitArgs).Wait()
        if err != nil || result != 0 {
            fmt.Fprintf(os.Stderr, "RevisionCommit failed: %v\n", err)
            os.Exit(1)
        }
        fmt.Println("Revision committed.")
    }

    // 8. Tear down the native runtime — always last.
    result, err = lore.Shutdown()
    if err != nil || result != 0 {
        fmt.Fprintf(os.Stderr, "Shutdown failed: %v\n", err)
        os.Exit(1)
    }
    fmt.Println("Done.")
}
```

### Step-by-step notes

1. **`lore.GlobalCallback`** — registers a process-wide handler for `LoreEventTag_LOG`. Returns a cleanup function; `defer` it. Call before `LogConfigure`.
2. **`lore.LogConfigure`** — unlike other operations, `LogConfigure` takes a pointer directly and returns `(int32, error)` with no builder/`.Wait()`. It must be called before any repository operation.
3. **`types.NewLoreGlobalArgs`** — allocates the global-args struct on the C heap. Build it once and pass `&globals` to every operation in the session.
4. **`types.NewLore<Op>Args`** — each operation gets its own args struct, allocated the same way. Each cleanup func must be deferred.
5. **`.Wait()`** — blocks until the operation finishes. Returns `(int32, error)`. A non-zero `int32` also indicates failure — check both signals.
6. **`lore.Shutdown()`** — same `(int32, error)` return, no builder. Always the last call in main.

### Adding a per-operation callback

Attach `.Callback(fn)` before `.Wait()` to handle events for a single operation:

```go
result, err := lore.FileStage(&globals, &stageArgs).
    Callback(func(event *types.LoreEventFFI, userContext uint64) {
        fmt.Printf("event tag: %v\n", event.Tag)
    }).
    Wait()
```

The event handler receives `*types.LoreEventFFI`; call `event.GetData()` and type-assert to the expected payload type for the tag you are handling (e.g. `*types.LoreLogEventDataFFI` for `LoreEventTag_LOG`).

## Online operations

Push and clone require a remote URL and authentication. The worked example above is offline (`Offline: true`). To go online:

1. Authenticate first from the CLI: `lore auth` (not handled by the SDK example).
2. Set `Offline: false` (or omit it) in `LoreGlobalArgs`.
3. Use a full remote URL for `RepositoryUrl` (e.g. `lore://hostname/MyRepo`).
4. After `RevisionCommit`, call `lore.BranchPush` then optionally `lore.RepositoryClone` with a separate `LoreGlobalArgs` pointing at the clone path.

See `reference/sdk/model.md` §7 for the full operation catalog and `reference/setup.md` for authentication setup.

## Operations and lifecycle

All operations, their argument types, the event tag catalog, log levels, error handling, and the `log_configure → operations → shutdown` lifecycle are described in `reference/sdk/model.md`. The Go SDK exposes the same 115 operations with PascalCase names; everything in that model document applies here.
