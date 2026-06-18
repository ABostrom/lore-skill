# Lore Skill — Design Spec

**Date:** 2026-06-18
**Status:** Approved (design); pending spec review → implementation plan
**Author:** Aaron (with Claude)

## 1. Purpose

A Claude Code **skill**, packaged as a shareable **plugin**, that helps people *use and learn* [Lore](https://lore.org/) — Epic Games' open-source, content-addressed version control system for code + large binary assets. The skill teaches the Lore mental model and drives the real Lore CLI and every published language SDK accurately, without inventing commands or API calls.

It is modeled deliberately on the existing, popular `ushell` skill (`~/.claude/skills/ushell/`), matching its anatomy section-for-section.

This is the **first of two** related deliverables. A Python TUI for setting up and interacting with Lore is a **separate, later project** and is out of scope here.

## 2. Goals & Non-Goals

### Goals
- Get someone from zero to a working Lore workspace (install, init/clone, local vs online/server mode, auth).
- Drive everyday version control via the Lore **CLI** (status, stage, commit, branch/switch, push, sync, hydrate/sparse workspaces).
- Teach and apply the **SDK** across all four published languages — Python, JavaScript, C#, Go — over their shared operation/lifecycle model.
- Teach Lore **concepts** ("learn Lore"): architecture, content-addressing / Merkle trees, offline-vs-online, on-demand hydration & sparse workspaces.
- Diagnose Lore CLI/SDK **failures**.

### Non-Goals (YAGNI)
- The Python TUI (separate project).
- A standalone CLI wrapper — the skill drives the real `lore` CLI/SDK directly.
- A full C/Rust native-API reference. The CLI is treated as the core surface; SDKs are the API story. The C ABI is mentioned only lightly in `concepts.md` to explain that all SDKs bind to it.
- Covering unpublished/hypothetical SDKs.

## 3. Distribution

Packaged as a **Claude Code plugin** with marketplace metadata from the start, so the user's team and the community can install it.

## 4. Repository / Plugin Layout

```
E:\Work\lore-skill\
  .claude-plugin\
    plugin.json            # plugin manifest (name, version, description, author, etc.)
    marketplace.json       # marketplace entry so others can install
  skills\
    lore\
      SKILL.md             # the router (lean, always-loaded)
      reference\
        concepts.md        # "learn Lore": architecture, content-addressing, offline/online, hydration/sparse, glossary
        setup.md           # CLI install, repo init/clone, local-vs-server, auth, source build
        cli.md             # full CLI command/flag reference (daily VCS ops) — the core surface
        troubleshooting.md # failure diagnosis (CLI + SDK)
        sdk\
          model.md         # shared globals/args/callback/event lifecycle (universal across SDKs)
          python.md        # grounded in lore-python
          javascript.md    # grounded in lore-js
          dotnet.md        # grounded in lore-dotnet
          go.md            # grounded in lore-go
  README.md                # what the plugin is, how to install
  docs\superpowers\specs\  # this spec
  _reference-lore-*\       # cloned upstream SDK repos — grounding material, gitignored, NOT shipped
```

> Note: the exact plugin-manifest schema (`plugin.json` / `marketplace.json` field names and required keys) will be verified against current Claude Code plugin docs during implementation, not guessed.

## 5. `SKILL.md` Anatomy (mirrors ushell)

| ushell section | Lore equivalent |
|---|---|
| Frontmatter trigger description | Triggers: working in a Lore repo; installing Lore; init/clone a repo; status/stage/commit/branch/push/sync; hydrate/sparse workspaces; configuring local vs online/server mode; `lore auth`; running a local Lore server; using the `lore-vcs`/`lore-js`/`lore-dotnet`/`lore-go` SDK; or diagnosing a Lore failure. |
| Intro paragraph | One paragraph: content-addressed, Merkle-tree VCS for code + large binaries; CLI + multi-language SDKs over one C ABI. |
| Iron rules | (1) Every CLI command accepts `--help` — run it before guessing flags. (2) Don't invent commands or SDK operations. (3) Know whether you're in **offline** vs **online** mode before acting (the `offline` global flag is load-bearing). (4) SDK calls must `log_configure` first and `shutdown` last. |
| Detection gate | Is `lore` on PATH (CLI)? Is the cwd a Lore repo? For SDK: is the language binding installed / is `LORE_BUILD_PATH` needed? If not present → stop and tell the user (no silent fallback to git/p4). |
| Non-interactive invocation + return codes | CLI invocation notes + the canonical SDK pattern `Lore.<op>(globals, args).callback(handler).wait()` returning `0`/non-zero, plus the `log_configure` / `global_callback` / `shutdown` lifecycle. |
| Goal-directed planning | Lighter than ushell's, but the "work backwards from the artifact, verify preconditions" loop: commit → staged files → repo exists → installed. |
| Quick reference | **Two** "Want to… | Command/Call" tables: one **CLI** (verbs like `lore init`/`commit`/… — captured live, **not** assumed), one **SDK** (operations like `repository_create`, `file_stage`, `revision_commit`, `branch_push`, `repository_clone`, `repository_status`, `shutdown`). CLI verbs and SDK operation names are **not** assumed to map 1:1 — each table is grounded independently. |
| Concept clarifications ("Zen ↔ UAT" analog) | **offline vs online mode**; **globals-args vs op-args**; **callback/event model** (`LoreEventTag`, `LoreEventFFI.get_data()`). |
| Load reference when… | Pointers into `concepts.md`, `setup.md`, `cli.md`, `troubleshooting.md`, and `sdk/*`. |
| Anti-patterns | Don't assume git/Perforce syntax; don't skip `shutdown`; don't forget `offline=True` for local-only work; don't hand-roll FFI when the fluent API covers it; don't invent CLI verbs. |

## 6. SDK Coverage Model

All SDKs wrap the same C ABI and share an operation set + lifecycle. Structure reflects this:

- **`sdk/model.md`** — the universal mental model: global args vs operation args, the `op(globals, args).callback(handler).wait()` (or each language's idiom), the event/callback system, logging config, and shutdown. Language-agnostic.
- **`sdk/<language>.md`** — install + quickstart + the language-idiomatic worked example for that SDK (commit-a-file offline, then push/clone online), each grounded in its upstream repo.

The shared operation set (from `lore-python/examples/example.py`): `repository_create`, `file_stage`, `revision_commit`, `branch_push`, `repository_clone`, `repository_status`, plus `log_configure` / `global_callback` / `shutdown` lifecycle.

## 7. Grounding & Accuracy Strategy

The skill must not hallucinate. Each area is tied to a source of truth:

| Area | Grounding source | Confidence |
|---|---|---|
| Concepts/architecture | `epicgames.github.io/lore` (explanation, system-design) + `lore.org` | High |
| CLI reference | **Live `lore --help` capture from a Docker container** (Linux image with the Lore CLI installed), cross-checked against `epicgames.github.io/lore` Reference | High — grounded in real CLI output, not doc-scraping |
| Python SDK | Cloned `lore-python` (`example.py`, `example-native.py`, `README`); **plus** generated `lore.types` introspected after building `lore-python` inside the Docker container (the clone ships only `lore/__init__.py` — types are generated at build time) | High |
| JS / C# / Go SDKs | Cloned `lore-js`, `lore-dotnet`, `lore-go` repos | Medium-High (pending clone/scrape) |

**Rule applied to the author (Claude):** the same "don't invent" discipline the skill preaches applies while writing it. Anything that can't be verified from a source is flagged as unverified rather than fabricated. CLI flag detail that can't be confirmed from docs is marked accordingly.

**Version stamp:** Lore is new and fast-moving, so `SKILL.md` records the Lore CLI version and the SDK repo commit hashes it was verified against (captured in Phase 1), so future readers know its freshness baseline.

## 8. Implementation Phases (for the plan)

1. **Ground** — (a) stand up a **Docker container** (Linux) with the Lore CLI installed and capture `lore --help` for the top level and every subcommand; (b) clone `lore-js`, `lore-dotnet`, `lore-go`; (c) scrape `epicgames.github.io/lore` (concepts, CLI reference, how-to install/server, auth); (d) read `lore-python/examples/example-native.py` and the generated types surface. Capture verbatim command/API names. The container install method (prebuilt release binary vs `cargo build` vs the lib bundled with `pip install lore-vcs`) is determined at the start of this phase.
2. **Plugin scaffold** — `.claude-plugin/plugin.json` + `marketplace.json` (schema verified against current docs), `README.md`, `.gitignore` (exclude `_reference-*`).
3. **SKILL.md** — write the router using the §5 anatomy.
4. **reference/concepts.md** + **setup.md** + **cli.md** + **troubleshooting.md**.
5. **reference/sdk/model.md** + per-language pages.
6. **Verify** — cross-check every command/operation against grounding sources; confirm progressive-disclosure pointers resolve; sanity-check the skill loads.

## 9. Open Questions / Risks

- **CLI grounding via Docker:** CLI detail is captured live from `lore --help` inside a Docker container, removing the doc-only risk. Residual dependency: the Docker engine must be running, and a working Linux install path for the Lore CLI must be confirmed in Phase 1 (release binary, `cargo build`, or pip-bundled lib). If the container path fails, fall back to doc-scraping with unverified flags marked.
- **Plugin schema drift:** verify `plugin.json` / `marketplace.json` format against current Claude Code plugin docs before finalizing.
- **Non-Python SDK shape:** confirmed only after cloning those repos; the per-language pages depend on what each repo actually exposes.
