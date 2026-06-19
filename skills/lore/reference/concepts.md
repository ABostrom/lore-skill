# Lore Concepts

Lore is Epic's open-source, content-addressed version control system for code and large binary assets. This reference explains the architecture so the rest of the skill makes sense. Before reading: if you haven't installed Lore yet, start at `reference/setup.md`. For day-to-day commands, see `reference/cli.md`.

---

## Mental model: centralized but offline-capable

Lore is **centrally coordinated** — one remote deployment is the source of truth for durability, access control, and conflict resolution. That might sound like it requires constant connectivity, but it doesn't.

Lore divides its work into two independent subsystems:

1. **Storage subsystem** — a content-addressed immutable store (payloads, keyed by hash) plus a mutable key-value store (branch pointers, name mappings, metadata pointers). This layer is usable on its own via its public API; the VCS is one consumer of it, not a special case.
2. **Version control subsystem** — revisions, branches, merges, staging — built on top of the storage layer.

Every client holds its own full copy of the mutable store. That means committing, branching, staging, diffing against cached data, and switching branches all happen **locally without any network round-trip**. You only need the network to push commits upstream, pull new revisions, or hydrate content you haven't fetched yet.

---

## Content-addressing and BLAKE3

Every payload, tree node, and revision in Lore is keyed by its cryptographic hash:

- Hash function: **BLAKE3** (fast, parallel, cryptographically strong).
- A complete content **address** is **48 bytes**: 32-byte hash + 16-byte context. The context carries identity metadata (e.g. file IDs for move/copy tracking) without affecting deduplication — identical payloads share storage underneath regardless of their context.
- "Binary-first by design": Lore treats all data as opaque byte streams. Text-aware features layer on top; there is no special handling for text vs. binary at the storage level.

Because content is stored by hash, the same bytes are written exactly once. Two files with identical content share one storage entry. Two revisions that differ in one file share every unchanged tree node.

---

## The Merkle DAG and the 32-byte root hash

A Lore repository is a **Merkle tree**:

- File nodes hash from their payload (or fragment list for large files).
- Directory nodes hash from the sorted hashes of their children.
- The **root hash** (32 bytes) uniquely identifies the entire repository state — every byte is verifiable by walking down from it.

Revisions extend this into a **directed acyclic graph (DAG)**:

- A **revision** is an immutable snapshot; its identity is the hash of its serialized state.
- Each revision references its parent(s) by hash — one parent for normal commits, two on a merge.
- A **branch** is a mutable pointer (living in the mutable store) to a revision in this graph, analogous to a Git HEAD or a Perforce label.
- Because the graph is immutable and hash-linked, it is tamper-evident: any modification to past content changes its hash, breaking the chain.

---

## Partitions and isolation

A **16-byte partition identifier** scopes every content access. Sessions bind to a partition; cross-partition reads are forbidden at the API level even when the underlying hashes are identical.

This design decouples two concerns:

- **Deduplication** happens at storage layer, globally across all content.
- **Access isolation** is enforced per-partition at the API level.

The practical effect: a multi-tenant deployment deduplicates bytes storage-side without any tenant ever being able to read another tenant's content. Cross-partition reuse on upload requires proof of possessing the bytes — hash knowledge alone is not sufficient.

---

## Chunking strategy: FastCDC and fixed-size

Files exceeding the fragment-size threshold (~256 KiB ceiling) are split into **fragments**. Two strategies are available:

**Content-Defined Chunking (FastCDC)** — A rolling hash determines chunk boundaries. This produces excellent deduplication across edits (a small change near the start of a file doesn't invalidate all downstream chunks) but sacrifices canonical addressing: the same content can have multiple valid addresses depending on chunking history.

**Fixed-Size Chunking** — Boundaries fall at fixed offsets. Canonical addressing is guaranteed ("different address implies different content") but deduplication only covers byte-aligned identical regions.

**Recursive fragmentation**: when a fragment list itself exceeds the threshold (relevant for multi-terabyte files), the list is itself chunked into fragments, forming a tree. Readers fetch only the fragments covering their requested byte range — sparse reads scale with range, not file size. This is what makes Lore practical for game assets that are gigabytes per file.

---

## Offline vs. online mode

Two modes control whether Lore is allowed to touch the network.

**Offline mode** (`--offline` CLI global / `offline=True` SDK global arg):

- Works entirely against the local mutable + immutable store.
- Supports: `repository create`, `stage`, `commit`, `branch` (including `branch switch`), `diff`, `history`.
- Never makes network round-trips. Never lazy-fetches missing fragments — operations either succeed with cached data or decline cleanly.
- Use this when there is no remote, when network is unavailable, or when you don't want any implicit fetching.

**Online mode** (default when a remote is configured, or via `--remote`):

- Supports all offline operations plus: `clone`, `push`, `sync`, on-demand hydration.
- Missing fragments are fetched lazily from remote as needed (see Hydration below).
- Push converges local and remote via compare-and-swap: it succeeds atomically only if the remote's current state still matches what the client expected before uploading. Either the push succeeds fully or it fails cleanly — no partial state.

**Resumable transfer**: failed transfers leave already-delivered fragments intact. A subsequent transfer sends only the remaining fragments, in any order.

---

## On-demand hydration and sparse workspaces

Sparseness is the **default** in Lore, not an optional optimization. A workspace materializes only a declared subset of the repository to disk; everything else is fetched lazily when accessed.

### `.lore/view` — inbound filtering

Declares which subset of the repository is materialized locally. Paths outside the view are not written to disk; they remain available for lazy fetch in online mode.

### `.loreignore` — outbound filtering

Declares paths excluded from staging and committing. Content in these paths is never staged regardless of what the filesystem shows. This is analogous to `.gitignore` but is strictly an outbound filter — it does not affect what is hydrated.

### Lazy fetch behavior

When online, missing fragments are retrieved from remote on demand. This works for any branch already known to the local mutable store. In offline mode, lazy fetching never occurs — an operation on an un-hydrated path will decline rather than stall.

The local cache holds only actively-used data. Fragment-level deduplication queries run before transfer, so the client can probe whether content already exists on remote without retrieving it first.

---

## Links vs. layers

Lore has two mechanisms for composing repositories. They are not interchangeable.

### Links — versioned dependencies

A link embeds a reference to a specific revision of another repository, mounted at a path in the current tree. Links are stored as tree nodes with a target address; they travel with revisions, so every clone and every checkout sees identical linked content.

Traversing a link switches to the linked repository's partition and access control. This gives per-directory access control for free: a directory that needs its own ACL policy becomes its own repository, linked at the desired path.

**Use a link** when the composition belongs in the revision history — when every collaborator should see the same thing.

### Layers — local overlays

A layer mounts a subset of one repository into another per-instance, not stored in any revision. Two machines on the same revision can have different layer configurations. Layers never persist to the remote.

**Use a layer** when the composition belongs to the workstation — local tooling, machine-specific overrides, developer convenience mounts.

The CLI surface is `lore link` (e.g. `lore link list`) and `lore layer` (e.g. `lore layer list`).

---

## Obliteration

Lore supports removing content without rewriting Merkle history:

- **Fragment-level obliteration** removes the payload while preserving the address. Reads against an obliterated address return a typed absence, not corruption or an error indistinguishable from network failure.
- **File ID scoping**: obliteration scope is the file ID, not raw bytes. One file's fragments can be obliterated without touching another file's fragments, even if both happened to share identical bytes underneath.
- **Two-phase process**: an initial mark phase, then a cleanup phase. This prevents use-after-free: a reader that already holds a reference to a fragment before the mark phase can complete its read; subsequent readers see the typed absence.

Obliteration is the correct path for GDPR-style removal, accidentally committed secrets, or oversized assets that should never have entered the repository.

---

## API-first architecture: C ABI and SDK equality

The **C header is Lore's primary artifact**. Everything else — CLI, language bindings, IDE plugins — is a consumer of the same flat C ABI.

The storage API exposes: `write(fragment)`, `read(address)`, `exists(address)`, `obliterate(address)`, and `cas(key, expected, new)` (the compare-and-swap primitive used for the mutable store).

The version control API exposes: `commit()`, `branch()`, `merge()`, `rebase()`, `diff()`, `sync()`, `push()`, and more.

Language bindings for Rust, Python, JavaScript, .NET, and Go wrap these in language idioms, but they call the same underlying operations. **No operation is reachable only through a particular CLI flag or SDK method** — the CLI and every SDK are peers.

This matters for tool authors: you don't need to shell out to `lore` to automate Lore. Any SDK gives full access. See `reference/sdk/model.md` for the shared operation lifecycle, and the language-specific references for quickstarts.

---

## Open specification

Lore's on-disk and on-wire data formats, wire protocols, storage backend interfaces, and auth contracts are **publicly versioned independently of the implementation**. A conformant second implementation needs only to follow the specification, not reverse-engineer any binary.

Versioning policy:
- **Pre-1.0** (current): breaking changes can occur between minor versions. Always verify behavior against `lore --version` output (expect `lore 0.8.3+...`).
- **Post-1.0**: strict backwards compatibility. A newer library can always read what an older version wrote.

The implementation is MIT-licensed; the specifications enable third-party client, server, and storage-backend implementations.

---

## Glossary

**Address** — 48-byte identifier for a piece of stored content: 32-byte BLAKE3 hash + 16-byte context. The hash drives deduplication; the context carries identity metadata.

**BLAKE3** — The cryptographic hash function Lore uses for all content addressing. Fast, parallel, and collision-resistant.

**Branch** — A mutable pointer in the local (and remote) mutable store that tracks the latest revision on a line of work. Analogous to a Git branch or Perforce label.

**CAS (compare-and-swap)** — The atomic primitive used to advance mutable-store pointers. A push succeeds only if the remote's current value matches the client's expectation; otherwise it fails cleanly without partial state.

**FastCDC** — Content-Defined Chunking using a rolling hash to determine fragment boundaries. Better dedup across edits; non-canonical addressing.

**Fragment** — A chunk of a large file's payload, stored as an independent content-addressed unit. Readers fetch only fragments covering their requested byte range.

**Hydration** — Materializing file content from remote storage to the local workspace. Happens lazily on access in online mode; never happens in offline mode.

**Layer** — A per-instance, non-versioned overlay that mounts content from one repository into another. Does not persist to any revision.

**Link** — A versioned dependency: a tree node referencing a specific revision of another repository, mounted at a path. Travels with revisions; all collaborators see the same linked content.

**Merkle DAG** — The directed acyclic graph formed by Lore's revision chain, where each node's identity is the hash of its content and its references to parents.

**Mutable store** — The per-client (and per-remote) store holding branch pointers, name-to-ID mappings, and metadata pointers. Not content-addressed. Local and remote copies diverge during offline work and converge on push/fetch.

**Obliteration** — Two-phase process for removing a file's payload from storage while preserving its address. Reads after obliteration return typed absence, not corruption.

**Offline mode** — CLI `--offline` / SDK `offline=True`. All operations use only locally cached data; no network round-trips, no lazy fetches.

**Online mode** — Default when a remote is configured. Enables push, clone, sync, and lazy hydration of missing fragments.

**Partition** — A 16-byte scope identifier for content access. Sessions bind to one partition; cross-partition reads are forbidden at the API level even when underlying hashes match.

**Revision** — An immutable snapshot of the repository, identified by the hash of its serialized state. Forms a DAG by referencing parent revisions.

**Root hash** — The 32-byte BLAKE3 hash of the repository's top-level Merkle tree node. Uniquely identifies the entire repository state at a point in time.

**Sparse workspace** — A workspace where only a declared subset of the repository is materialized to disk. The default in Lore; non-materialized content is fetched on demand when online.

**`.lore/view`** — File inside the `.lore/` directory declaring which paths are materialized locally (inbound filter).

**`.loreignore`** — File at the repository root declaring paths excluded from staging and committing (outbound filter).
