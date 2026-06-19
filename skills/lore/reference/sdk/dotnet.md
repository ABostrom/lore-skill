# Lore SDK — C# / .NET

> Verified against lore-dotnet @ a56df73 on 2026-06-18. Package name: `LoreVcs`. Entry type: `Lore` static class in the `LoreVcs` namespace.

This page covers the C# / .NET binding only. Read `reference/sdk/model.md` first — it defines the universal operation shape, lifecycle, event/callback model, and error handling that all four SDKs share. This page adds only what is .NET-specific: install, namespace imports, C# casing, and a runnable worked example. For CLI setup see `reference/setup.md`.

---

## Install

Add the NuGet package to your project:

```bash
dotnet add package LoreVcs --project /<path-to>/project.csproj
```

`LoreVcs` carries no native library itself. The native `lorelib` is delivered by a companion `LoreVcs.runtime.<rid>` package that NuGet pulls in only during a RID-qualified restore. You must tell .NET which platform you are targeting.

**Recommended — set the RID once in your project file:**

```xml
<PropertyGroup>
  <RuntimeIdentifier>linux-x64</RuntimeIdentifier>
</PropertyGroup>
```

Then restore and run with no extra flags:

```bash
dotnet run --project /<path-to>/project.csproj
```

**Alternative — pass the RID on each command:**

```bash
dotnet run --project /<path-to>/project.csproj -r linux-x64
```

Supported runtime identifiers:

| Platform | RID |
|---|---|
| macOS ARM64 | `osx-arm64` |
| Windows x64 | `win-x64` |
| Linux x64 | `linux-x64` |

---

## Namespace imports

```csharp
using LoreVcs;
using LoreVcs.Types;
using LoreVcs.Types.Args;
using LoreVcs.Types.Enums;
using LoreVcs.Types.Events;
```

The high-level fluent API lives in `LoreVcs` (entry point: `Lore` static class). A low-level C-like wrapper around the underlying FFI is available under `LoreVcs.Interop` for advanced use cases; prefer the fluent API for everything the high-level surface covers.

---

## C# naming conventions

The `Lore` static class and all arg/event types follow PascalCase throughout. The mapping from the universal model (described in `reference/sdk/model.md` in Python/snake_case) is mechanical:

| Universal (Python form) | C# form |
|---|---|
| `Lore.repository_create(g, a)` | `Lore.RepositoryCreate(g, a)` |
| `Lore.file_stage(g, a)` | `Lore.FileStage(g, a)` |
| `Lore.revision_commit(g, a)` | `Lore.RevisionCommit(g, a)` |
| `Lore.branch_push(g, a)` | `Lore.BranchPush(g, a)` |
| `Lore.repository_clone(g, a)` | `Lore.RepositoryClone(g, a)` |
| `Lore.log_configure(cfg)` | `Lore.LogConfigure(cfg)` |
| `Lore.global_callback(tag, fn)` | `Lore.GlobalCallback(tag, fn)` |
| `Lore.shutdown()` | `Lore.Shutdown()` |
| `LoreGlobalArgs(repository_path=..., offline=...)` | `new LoreGlobalArgs { RepositoryPath = ..., Offline = ... }` |
| `LoreFileStageArgs(paths=[...])` | `new LoreFileStageArgs { Paths = new string[] { ... } }` |
| `LoreRevisionCommitArgs(message=...)` | `new LoreRevisionCommitArgs { Message = ... }` |
| `LoreEventTag.LOG` | `LoreEventTag.LOG` |
| `LoreLogLevel.DEBUG` | `LoreLogLevel.DEBUG` |

**Args objects are `IDisposable`.** Wrap them in `using var` declarations (or dispose explicitly) so the underlying FFI memory is released promptly.

**`GlobalCallback` returns an `IDisposable`** — wrap it in `using var` too, so the process-wide handler is unregistered when it goes out of scope.

---

## Worked example — offline commit flow

This is the minimal offline workflow: configure logging, create a repository, stage two files, commit a revision, then shut down. It is drawn directly from `examples/example/Program.cs` in the lore-dotnet repository.

```csharp
using System;
using System.IO;
using LoreVcs;
using LoreVcs.Types;
using LoreVcs.Types.Args;
using LoreVcs.Types.Enums;
using LoreVcs.Types.Events;

// --- paths ---
string repositoryName = "MyRepo-" + Guid.NewGuid().ToString();
string repositoryPath = $"./LoreRepositories/{repositoryName}";
string repositoryUrl  = repositoryName;   // offline: URL is just the repo name

// --- 1. configure logging (always first) ---
Lore.LogConfigure(new LoreLogConfig { FilePath = "./LoreRepositories", File = true });

// --- 2. optional: process-wide log handler (IDisposable) ---
using var globalLogger = Lore.GlobalCallback(
    LoreEventTag.LOG,
    (loreEvent, userContext) =>
    {
        var logEvent = loreEvent.GetData<LoreLogEventDataFFI>();
        if (logEvent.Level > LoreLogLevel.DEBUG)
            Console.WriteLine(logEvent.Message);
    }
);

// --- 3. global args — reuse across all operations on this repository ---
using var globalArgs = new LoreGlobalArgs { RepositoryPath = repositoryPath, Offline = true };

// --- 4. create the repository ---
using var repoArgs = new LoreRepositoryCreateArgs { RepositoryUrl = repositoryUrl };
int result = Lore.RepositoryCreate(globalArgs, repoArgs)
    .Callback((evt, ctx) =>
    {
        if (evt.Tag == LoreEventTag.REPOSITORY_CREATE)
        {
            var data = evt.GetData<LoreRepositoryCreateEventDataFFI>();
            Console.WriteLine($"Created: {data.Name}");
        }
    })
    .Wait();
if (result != 0) { Console.Error.WriteLine("RepositoryCreate failed"); Environment.Exit(1); }

// --- 5. write files into the repository workspace ---
string[] filePaths =
{
    $"./LoreRepositories/{repositoryName}/file.txt",
    $"./LoreRepositories/{repositoryName}/log.txt",
};
foreach (string path in filePaths)
    File.WriteAllText(path, "hello lore");

// --- 6. stage files ---
using var stageArgs = new LoreFileStageArgs { Paths = filePaths };
result = Lore.FileStage(globalArgs, stageArgs).Callback((evt, ctx) => { }).Wait();
if (result != 0) { Console.Error.WriteLine("FileStage failed"); Environment.Exit(1); }

// --- 7. commit the revision ---
using var commitArgs = new LoreRevisionCommitArgs { Message = "Initial Commit" };
result = Lore.RevisionCommit(globalArgs, commitArgs).Callback((evt, ctx) => { }).Wait();
if (result != 0) { Console.Error.WriteLine("RevisionCommit failed"); Environment.Exit(1); }

// --- 8. shut down (always last) ---
Lore.Shutdown();
```

### Online extension (push + clone)

When `Offline` is `false` and a remote URL is available, extend the session after step 7 and before `Shutdown()`:

```csharp
// push the committed branch to the remote
using var pushArgs = new LoreBranchPushArgs();
result = Lore.BranchPush(globalArgs, pushArgs).Callback((evt, ctx) => { }).Wait();

// clone the repository back to a different local path
using var globalArgsClone = new LoreGlobalArgs { RepositoryPath = repositoryPath + "_clone" };
using var cloneArgs = new LoreRepositoryCloneArgs { RepositoryUrl = repositoryUrl };
result = Lore.RepositoryClone(globalArgsClone, cloneArgs).Callback((evt, ctx) => { }).Wait();
```

Authentication is not handled by the SDK in these examples. If the remote requires it, run `lore auth` from the CLI before invoking.

---

## Lifecycle summary

The four-step bracket is identical to every other Lore SDK (see `reference/sdk/model.md` §3):

1. `Lore.LogConfigure(...)` — **first**, before any operation.
2. `Lore.GlobalCallback(...)` — optional, registers process-wide handlers (e.g. for `LoreEventTag.LOG`).
3. Operations — any `Lore.<Op>(globalArgs, opArgs).Callback(fn).Wait()` calls.
4. `Lore.Shutdown()` — **last**, releases the native runtime.

Skipping `Shutdown()` leaks the native runtime. Build `LoreGlobalArgs` once and reuse it across all operations on the same repository.

---

## Reading event payloads

Switch on `loreEvent.Tag` inside your callback, then call `loreEvent.GetData<T>()` with the matching event-data type. Example tags and their payload types:

| `LoreEventTag` | Payload type (C#) |
|---|---|
| `LOG` | `LoreLogEventDataFFI` |
| `REPOSITORY_CREATE` | `LoreRepositoryCreateEventDataFFI` |
| `REPOSITORY_STATUS_FILE` | `LoreRepositoryStatusFileEventDataFFI` |

The `LoreLogEventDataFFI` payload exposes at least `.Level` (`LoreLogLevel`) and `.Message` (`string`). <!-- UNVERIFIED: full field lists for event payload types beyond these two confirmed fields — not exhaustively enumerated in the examples. -->

---

## Minimal status example (from the README)

```csharp
using LoreVcs;
using LoreVcs.Types;
using LoreVcs.Types.Args;
using LoreVcs.Types.Enums;
using LoreVcs.Types.Events;

Lore.LogConfigure(new LoreLogConfig
{
    File = true,
    FilePath = "/path/to/log/directory",
    Level = LoreLogLevel.DEBUG,
});

var globalArgs = new LoreGlobalArgs { RepositoryPath = "/path/to/local/repository" };
var statusArgs = new LoreRepositoryStatusArgs { Staged = true, Scan = true };

Lore.RepositoryStatus(globalArgs, statusArgs)
    .Callback((evt, ctx) =>
    {
        if (evt.Tag == LoreEventTag.REPOSITORY_STATUS_FILE)
        {
            var statusEvent = evt.GetData<LoreRepositoryStatusFileEventDataFFI>();
            Console.WriteLine(statusEvent.Path);
        }
    })
    .Wait();

Lore.Shutdown();
```

Note: the README minimal example omits `Shutdown()` for brevity; always include it in production code.

---

## Operations and lifecycle — see model.md

Every detail about operation semantics, the full operation catalog (115 methods), `LoreEventTag` values, `LoreLogLevel`, `LoreErrorCode`, global vs. op args, and the event/callback contract is in `reference/sdk/model.md`. The C# SDK exposes the same operations; the names differ only in casing (see the table above).
