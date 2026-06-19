# Lore Setup Reference

> Verified against Lore CLI 0.8.3+201 on 2026-06-18.

---

## Install the CLI

### Prebuilt binaries (recommended)

Official releases are published at `https://github.com/EpicGames/lore/releases`. The v0.8.3 release includes prebuilt CLI archives for all major platforms:

| Platform | Archive |
|---|---|
| Linux x86_64 | `lore-v0.8.3-x86_64-unknown-linux-gnu.tar.gz` |
| Linux ARM64 (Neoverse) | `lore-v0.8.3-aarch64-unknown-linux-gnu-neoverse-512tvb.tar.gz` |
| macOS ARM64 | `lore-v0.8.3-aarch64-apple-darwin.tar.gz` |
| Windows x64 (zip) | `lore-v0.8.3-x86_64-pc-windows-msvc.zip` |
| Windows x64 (MSI installer) | `lore-setup-v0.8.3-x86_64-pc-windows-msvc.msi` |

**The fastest install path uses the official install script**, which downloads the correct binary for your platform and updates PATH:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/EpicGames/lore/main/scripts/install.sh | bash
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/EpicGames/lore/main/scripts/install.ps1 | iex
```

Open a new terminal session after running the script so PATH changes take effect.

**Manual install (Linux x86_64 shown):**

```bash
curl -L -O https://github.com/EpicGames/lore/releases/download/v0.8.3/lore-v0.8.3-x86_64-unknown-linux-gnu.tar.gz
tar -xzf lore-v0.8.3-x86_64-unknown-linux-gnu.tar.gz
sudo mv lore /usr/local/bin/lore && sudo chmod +x /usr/local/bin/lore
```

Without `sudo`, install to a user-local directory instead:

```bash
mkdir -p "$HOME/.local/bin"
mv lore "$HOME/.local/bin/lore" && chmod +x "$HOME/.local/bin/lore"
export PATH="$HOME/.local/bin:$PATH"   # persist in ~/.bashrc or ~/.zshrc
```

**Verify:**

```
lore --version
# → lore 0.8.3+...
```

### Shell completions (optional)

```bash
lore completions zsh ~/.zsh/completions                                      # Zsh
lore completions bash > ~/.local/share/bash-completion/completions/lore      # Bash
```

```powershell
lore completions powershell | Out-String | Invoke-Expression                 # PowerShell
```

### Build from source

Requires the Rust toolchain (`https://rustup.rs`) and a local clone of the Lore repository.

```bash
cargo build --release -p lore-client --bin lore
# Output: target/release/lore  (Unix)  or  target\release\lore.exe  (Windows)
```

Copy the resulting binary to a directory on PATH. Building from source is only needed when you are modifying the Lore core; for all other use cases, prefer a prebuilt release.

---

## Create or clone a repository

### Create a new repository

```
lore repository create <url> [OPTIONS]
```

The `<url>` positional argument is the repository URL. For a local offline repository, use the `lore://local/<name>` scheme. To place the repository at a specific path, pass `--repository <path>`:

```bash
# Local (offline) repository
lore repository create lore://local/myproject --repository ./myproject --offline

# Repository on a remote Lore server
lore repository create lore://server.example.com/myproject --repository ./myproject
```

Key options (pass `lore repository create --help` for the full list):

| Flag | Meaning |
|---|---|
| `--repository <path>` | Directory to create the repository in |
| `--offline` | Create with no network access (local only) |
| `--description <text>` | Optional human-readable description |
| `--use-shared-store` | Use the system shared store instead of a per-repo immutable store |

### Clone an existing repository

```
lore clone <url> [path]
```

`<url>` is required; `[path]` is the local directory to clone into (optional — defaults to a directory named after the repository).

```bash
lore clone lore://server.example.com/myproject
lore clone lore://server.example.com/myproject ./local-copy
```

Key options:

| Flag | Meaning |
|---|---|
| `--branch <branch>` | Sync a specific branch |
| `--revision <revision>` | Sync to a specific revision |
| `--bare` | Fetch only the revision tree (no files hydrated) |
| `--use-shared-store` | Use the shared store instead of a local immutable store |

`lore clone` requires network access to the remote. For local-only work, use `lore repository create ... --offline` instead.

---

## Local vs online (server) mode

### Offline mode

Pass `--offline` (CLI global flag) to work entirely against the local store. Offline mode supports: `repository create`, `stage`, `commit`, `branch` (including `branch switch`), `diff`, and `history`. It never makes network round-trips and never lazy-fetches content from a remote.

```bash
lore repository create lore://local/myproject --repository ./myproject --offline
lore stage ./myproject/file.txt --repository ./myproject
lore commit 'Initial commit' --identity alice --repository ./myproject
```

Operations that require a remote — `clone`, `push`, `sync`, and on-demand file hydration — are not available offline.

### Running a local Lore server

A local `loreserver` gives you a full online workflow without an external host. The server binary is available as a separate release asset:

| Platform | Archive |
|---|---|
| Linux x86_64 | `loreserver-v0.8.3-x86_64-unknown-linux-gnu.tar.gz` |
| macOS ARM64 | `loreserver-v0.8.3-aarch64-apple-darwin.tar.gz` |
| Windows x64 | `loreserver-v0.8.3-x86_64-pc-windows-msvc.zip` |

The server install script accepts `--server` to download only the server binary:

```bash
curl -fsSL https://raw.githubusercontent.com/EpicGames/lore/main/scripts/install.sh | bash -s -- --server
```

```powershell
$env:LORE_SERVER=1; irm https://raw.githubusercontent.com/EpicGames/lore/main/scripts/install.ps1 | iex
```

The server uses ports **41337** (TCP + UDP, QUIC/gRPC) and **41339** (TCP, HTTP health check). Both must be available.

**Quick test run (ephemeral, foreground):**

```bash
~/.local/bin/loreserver                           # Linux/macOS
& "$env:USERPROFILE\bin\loreserver.exe"           # Windows
```

**Persistent setup with TLS (Linux/macOS):**

```bash
mkdir -p /opt/loreserver/config /opt/loreserver/certs

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout /opt/loreserver/certs/key.pem \
  -out    /opt/loreserver/certs/cert.pem \
  -days 365 -subj "/CN=localhost" \
  -addext "subjectAltName=IP:127.0.0.1,DNS:localhost"
```

Create `/opt/loreserver/config/local.toml`:

```toml
[server.quic.certificate]
cert_file = "/opt/loreserver/certs/cert.pem"
pkey_file = "/opt/loreserver/certs/key.pem"

[immutable_store.local]
path = "/opt/loreserver/store"
flush_delay_seconds = 10

[mutable_store.local]
path = "/opt/loreserver/store"
flush_delay_seconds = 10
```

Start with the config directory:

```bash
~/.local/bin/loreserver --config /opt/loreserver/config
```

**Docker:**

```bash
docker build --platform linux/amd64 -f lore-server/Dockerfile -t lore-server .

docker run -d --name lore-server \
  -p 41337:41337/tcp -p 41337:41337/udp -p 41339:41339 \
  -v "$PWD/cert.pem:/etc/lore/cert.pem:ro" \
  -v "$PWD/key.pem:/etc/lore/key.pem:ro" \
  -v "$PWD/local.toml:/etc/lore/config/local.toml:ro" \
  -v ~/lore-data:/data \
  lore-server
```

Use `--platform linux/arm64` for AWS Graviton3.

**Health check:**

```bash
curl -i http://127.0.0.1:41339/health_check
# → HTTP/1.1 200 OK
```

---

## Authentication

Authentication is only needed for operations against a remote server (`clone`, `push`, `sync`, `lore login`). Local offline work requires no authentication.

### Interactive login

`lore login` is a top-level alias for `lore auth login`:

```
lore login [OPTIONS] [remote-url]
lore auth login [OPTIONS] [remote-url]
```

Running either command without `--token` opens a browser for interactive authentication. Pass `--no-browser` to print an auth URL instead of launching a browser (useful in headless environments).

```bash
lore login lore://server.example.com
lore login lore://server.example.com --no-browser
```

### Non-interactive / token-based login

```bash
lore login lore://server.example.com \
  --token-type api-key \
  --token <TOKEN>
```

`--token-type` accepts `api-key`, `eg1`, or `lore`. `--auth-url` is required when using `--token` outside a repository that has no `remote_url` configured:

```bash
lore login --token-type api-key --token <TOKEN> \
  --auth-url ucs-auth://auth.example.com
```

### Other auth subcommands

```
lore auth list     # list all stored authentication identities
lore auth info <url>  # display identity information for a URL
lore auth logout   # remove stored tokens for a remote
lore auth clear    # clear all stored authentication data
```

---

## Identity

Lore records a **creator** and **committer** on every revision. A fresh install has no default identity configured. Attempting to commit without one fails with exit code 1:

```
[Error] No commit identity configured; pass --identity or set identity in .lore/config.toml
```

**Per-commit (flag):**

```bash
lore commit 'Add feature' --identity alice
```

**Persistent (config file):**

Add `identity` to the per-repository `.lore/config.toml`:

```toml
identity = "alice"
```

Once set, `--identity` is not required on every commit. The `--identity` global flag, when passed, overrides the config value for that invocation.

### `.lore/config.toml` reference

Key fields for setup:

| Field | Description |
|---|---|
| `identity` | Identity recorded on commits |
| `remote_url` | URL of the remote repository |

`[store]` table (tuning only, defaults are safe):

| Field | Default | Description |
|---|---|---|
| `max_capacity` | 10 MiB | Local store cache capacity (bytes) |
| `max_size` | 10 GiB | Maximum local store size (bytes) |
| `eviction_delay` | 10 s | Cache eviction delay (seconds) |
| `compaction_delay` | 30 s | Store compaction delay (seconds) |
| `verify_write` | false | Verify content hash after write |

User-level defaults live at `~/.config/lore/cli.toml` (Linux/macOS).

---

## SDK install per language

### Python

```
pip install lore-vcs
```

or with `uv`:

```
uv pip install lore-vcs
```

The `lore-vcs` package ships the prebuilt native library. No separate `liblore` download or environment variable is needed for end-user installs. See `reference/sdk/python.md` for a full worked example.

### JavaScript

<!-- UNVERIFIED: no JS SDK install command was verified from available sources. See reference/sdk/javascript.md for current install instructions. -->

### C# / .NET

<!-- UNVERIFIED: no .NET SDK install command was verified from available sources. See reference/sdk/dotnet.md for current install instructions. -->

### Go

<!-- UNVERIFIED: no Go SDK install command was verified from available sources. See reference/sdk/go.md for current install instructions. -->

All four language SDKs bind to the same C ABI (`liblore`). The CLI is itself a consumer of that same ABI — it holds no privileged position over the SDKs.

---

## Building the Python bindings from source

Use this path when you are modifying the Lore C/Rust core alongside the Python SDK, or when `pip install lore-vcs` is not appropriate for your workflow.

### 1. Get the C library

**Option A — build from source:**

```bash
git clone https://github.com/EpicGames/lore
cd lore
cargo build --release
export LORE_BUILD_PATH="$(pwd)/target/release"
```

**Option B — download a prebuilt `liblore` archive:**

Download the appropriate `liblore-v0.8.3-<platform>.tar.gz` from the GitHub release page, extract it, and point `LORE_BUILD_PATH` at the directory containing the library and headers:

```bash
export LORE_BUILD_PATH="/path/to/extracted/liblore"
```

### 2. Clone the Python SDK and create a virtual environment

```bash
git clone https://github.com/EpicGames/lore-python
cd lore-python
uv venv .venv && source .venv/bin/activate
uv pip install --group dev
```

### 3. Generate the bindings

The packages `lore.types`, `lore.include`, and `lore.lib` are generated from the C library — they are not checked into the repository. Run the generators before the editable install:

```bash
uv run --no-project python find_lorelib.py
uv run --no-project python generator/generate.py
```

`--no-project` prevents `uv` from trying to build `lore-vcs` before the generated packages exist.

### 4. Editable install

```bash
uv pip install -e .
```

Changes to the `lore` package source are immediately available in the active environment. If you change anything under `generator/templates/` or pull a new `liblore` binary, re-run step 3 — the editable install does not need to be re-run.
