# scripts

## `validate_plugin.py`

A stdlib-only Python 3 script that validates this repo is a well-formed Claude
Code plugin and that the skill docs haven't rotted. It is the source of truth
for CI (see `.github/workflows/validate.yml`).

### What it checks

1. **`.claude-plugin/plugin.json`** parses as JSON and has a `name`.
2. **`.claude-plugin/marketplace.json`** parses as JSON and has `name`,
   `owner.name`, and a non-empty `plugins[]` where each entry has `name` + `source`.
3. **SKILL.md frontmatter** — every `SKILL.md` under `skills/` has YAML
   frontmatter containing `name:` and `description:`. Uses PyYAML if installed,
   otherwise a regex check (no dependency required).
4. **No grounding leakage** — fails if any shipped file under `skills/` mentions
   the author-only, gitignored directories (`_grounding`, `_reference-lore`).
5. **Link integrity** — every relative `reference/...md` path mentioned in any
   `skills/lore/**/*.md` file must resolve to an existing file on disk.
   Fails on dangling links.
6. **UNVERIFIED markers** — counts `UNVERIFIED` occurrences across `skills/` and
   prints them as a **warning** (visible, but never a failure).

The script exits non-zero if any check fails (warnings do not fail it) and
prints a `PASS: N checks` / `FAIL: ...` summary.

### Run it locally

```sh
python scripts/validate_plugin.py
```

No third-party packages are required. It runs the same on Windows and Linux,
and discovers files by walking `skills/`, so it can be run from the repo root.
