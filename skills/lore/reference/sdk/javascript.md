# Lore SDK — JavaScript / TypeScript

This is the JavaScript and TypeScript binding for the Lore SDK (`lore-js`, package `@lore-vcs/sdk`). It targets Node.js and is available in both ESM and CommonJS flavors. The underlying mechanics — the `lore.<op>(globals, args).callback(fn).waitAsync()` call shape, the `log_configure`→operations→`shutdown` lifecycle, global vs. operation args, and the event/tag model — are identical to every other Lore SDK; read `reference/sdk/model.md` for the full shared model. This page covers only the JavaScript-specific surface: install, import paths, naming conventions, and a runnable offline example. For CLI setup and authentication see `reference/setup.md`.

> **Verified against `lore-js` @ commit `396ad34` (lore-js repo), bound against liblore 0.8.3+201.**

## Install

```bash
npm install @lore-vcs/sdk
```

The package ships platform-specific optional dependencies (`@lore-vcs/sdk-amd64-unknown-linux`, `@lore-vcs/sdk-amd64-unknown-windows`, `@lore-vcs/sdk-arm64-apple-darwin`, `@lore-vcs/sdk-arm64-graviton-linux`) that carry the prebuilt native library for each supported platform. npm resolves the right one automatically at install time.

## Import paths

The package exports several sub-paths. The ones used in normal work:

| What you need | Import path |
|---|---|
| High-level fluent API (`lore` singleton) | `@lore-vcs/sdk` |
| Types only (`LoreLogConfig`, …) | `@lore-vcs/sdk/types` |
| Arg types (`LoreGlobalArgs`, `LoreFileStageArgs`, …) | `@lore-vcs/sdk/types/args` |
| Enum types (`LoreEventTag`, `LoreLogLevel`) | `@lore-vcs/sdk/types/enums` |
| Event types (`LoreEventFFI`, `LoreEvent`) | `@lore-vcs/sdk/types/events` |
| Low-level C-like FFI wrapper | `@lore-vcs/sdk/native` |

The low-level `@lore-vcs/sdk/native` path mirrors the underlying FFI directly; use it only for operations the high-level `lore` singleton doesn't expose.

```typescript
import { lore } from "@lore-vcs/sdk";
import { LoreEventTag, LoreLogLevel } from "@lore-vcs/sdk/types/enums";
import type { LoreEventFFI, LoreEvent } from "@lore-vcs/sdk/types/events";
import type {
  LoreGlobalArgs,
  LoreRepositoryCreateArgs,
  LoreFileStageArgs,
  LoreRevisionCommitArgs,
} from "@lore-vcs/sdk/types/args";
import type { LoreLogConfig } from "@lore-vcs/sdk/types";
```

## Naming conventions vs. the shared model

The JavaScript SDK uses **camelCase** throughout. The mapping from the shared model (Python snake_case) is mechanical:

| Shared model (Python) | JavaScript (`lore-js`) |
|---|---|
| `lore.log_configure(...)` | `lore.logConfigure(...)` |
| `lore.global_callback(tag, fn)` | `lore.globalCallback(tag, fn)` |
| `lore.repository_create(g, a)` | `lore.repositoryCreate(g, a)` |
| `lore.file_stage(g, a)` | `lore.fileStage(g, a)` |
| `lore.revision_commit(g, a)` | `lore.revisionCommit(g, a)` |
| `lore.branch_push(g, a)` | `lore.branchPush(g, a)` |
| `lore.repository_clone(g, a)` | `lore.repositoryClone(g, a)` |
| `lore.shutdown()` | `lore.shutdown()` |
| `LoreGlobalArgs.repository_path` | `LoreGlobalArgs.repositoryPath` |
| `LoreGlobalArgs.offline` | `LoreGlobalArgs.offline` (unchanged) |
| `LoreRepositoryCreateArgs.repository_url` | `LoreRepositoryCreateArgs.repositoryUrl` |
| `LoreRevisionCommitArgs.message` | `LoreRevisionCommitArgs.message` (unchanged) |

**Async suffix.** Where Python uses `.wait()`, JavaScript uses `.waitAsync()` (returns a `Promise`). Operations are `async`-friendly throughout.

**Three consumption patterns.** JavaScript exposes three ways to consume an operation's event stream; choose based on what you need:

| Pattern | When to use |
|---|---|
| `.callback(fn).waitAsync()` | Per-event side effects; `await` completion |
| `.filterByType(LoreEventTag.X).collectAsync()` | Collect only matching events into an array |
| `.asyncIter()` | Iterate events with `for await … of` |

## Worked example — offline commit

This is the offline path from `examples/esm/example.ts` in the lore-js repo, condensed to the essential sequence. It creates a local repository, stages two files, commits a revision, and shuts down — entirely without network access.

```typescript
import * as fs from "node:fs";
import { lore } from "@lore-vcs/sdk";
import { LoreEventTag, LoreLogLevel } from "@lore-vcs/sdk/types/enums";
import type { LoreEventFFI, LoreEvent } from "@lore-vcs/sdk/types/events";
import type {
  LoreGlobalArgs,
  LoreRepositoryCreateArgs,
  LoreFileStageArgs,
  LoreRevisionCommitArgs,
} from "@lore-vcs/sdk/types/args";
import type { LoreLogConfig } from "@lore-vcs/sdk/types";

const REPO_PATH = "./my-repo";
const LOG_DIR   = "./lore-logs";

// Inspect COMPLETE events for non-zero status codes
function eventHandler(event: LoreEventFFI) {
  if (event.tag === LoreEventTag.COMPLETE && event.data.status !== 0) {
    console.error(`Operation ended with status ${event.data.status}`);
  }
}

async function run() {
  // 1. Configure logging — always first
  const logConfig: LoreLogConfig = {
    file: true,
    filePath: LOG_DIR,
    level: LoreLogLevel.DEBUG,
  };
  lore.logConfigure(logConfig);

  // 2. Register a process-wide log handler (optional)
  lore.globalCallback(LoreEventTag.LOG, (event) => {
    if (event.data.level > LoreLogLevel.DEBUG) {
      console.log(event.data.message);
    }
  });

  // 3. Build globals once; reuse across all operations
  const globals: LoreGlobalArgs = {
    repositoryPath: REPO_PATH,
    offline: true,          // local-only: no network round-trips
  };

  // 4. Create the repository
  //    Using filterByType + collectAsync to capture the REPOSITORY_CREATE event
  const createArgs: LoreRepositoryCreateArgs = { repositoryUrl: "my-repo" };
  const events: LoreEvent[] = await lore
    .repositoryCreate(globals, createArgs)
    .filterByType(LoreEventTag.REPOSITORY_CREATE)
    .collectAsync();
  console.log("Repository created, id:", events[0]?.data?.id ?? "unknown");

  // 5. Write files into the repository directory, then stage them
  //    (lore-js does not write files for you — write them first, then stage)
  fs.writeFileSync(`${REPO_PATH}/hello.txt`, "Hello, Lore!");
  fs.writeFileSync(`${REPO_PATH}/notes.txt`, "Some notes.");

  const stageArgs: LoreFileStageArgs = {
    paths: [`${REPO_PATH}/hello.txt`, `${REPO_PATH}/notes.txt`],
  };
  // Using asyncIter to process events inline
  for await (const event of lore.fileStage(globals, stageArgs).asyncIter()) {
    if (event.tag === LoreEventTag.LOG && event.data.level > LoreLogLevel.DEBUG) {
      console.log(event.data.message);
    }
  }
  console.log("Files staged");

  // 6. Commit the staged changes
  //    message is a field on the args object — there is no -m shorthand
  const commitArgs: LoreRevisionCommitArgs = { message: "Initial commit" };
  await lore
    .revisionCommit(globals, commitArgs)
    .callback(eventHandler)
    .waitAsync();
  console.log("Revision committed");

  // 7. Tear down the native runtime — always last
  lore.shutdown();
}

void run();
```

### Key points

- **`offline: true`** in `LoreGlobalArgs` prevents any network access. Omit it (or set `false`) only when you need `repositoryClone`, `branchPush`, or on-demand hydration.
- **`lore.logConfigure` must come first**, before any other call.
- **`lore.shutdown()` must come last**; omitting it leaks the native runtime.
- The commit `message` goes on `LoreRevisionCommitArgs`, mirroring the CLI's positional argument — there is no `-m` flag equivalent.
- `LoreGlobalArgs` is a plain object literal in TypeScript (not a class constructor), so you build it inline or as a `const`.

## Online steps (push and clone)

When working against a remote, authenticate first via the CLI (`lore login <remote-url>`) and pass the remote URL in `repositoryUrl`. Then after committing:

```typescript
import type { LoreBranchPushArgs, LoreRepositoryCloneArgs } from "@lore-vcs/sdk/types/args";

// Push the current branch
const pushArgs: LoreBranchPushArgs = {};
await lore.branchPush(globals, pushArgs).callback(eventHandler).waitAsync();

// Clone to a second path
const cloneArgs: LoreRepositoryCloneArgs = { repositoryUrl: REMOTE_URL };
await lore
  .repositoryClone({ ...globals, repositoryPath: CLONE_PATH }, cloneArgs)
  .callback(eventHandler)
  .waitAsync();
```

Authentication is not handled by the SDK. Run `lore login` or `lore auth` from the CLI before invoking online operations.

## CommonJS

All the same types and methods are available under CommonJS via `require`. The package exports both `dist/index.js` (ESM) and `dist/index.cjs` (CJS), so Node.js resolves the correct format automatically. The lore-js repo includes `examples/cjs/example.cjs` with the identical operation sequence in CommonJS syntax.

## Operation set and lifecycle

The JavaScript SDK exposes the same 115 operations as every other Lore binding. Method names are the camelCase form of the names in `reference/sdk/model.md` (e.g. `revision_commit` → `revisionCommit`). The lifecycle — `logConfigure` first, operations in the `(globals, args).callback(fn).waitAsync()` shape, `shutdown` last — follows the shared model exactly. See `reference/sdk/model.md` for the full operation catalog, event tag reference, `LoreLogLevel` values, and error handling.
