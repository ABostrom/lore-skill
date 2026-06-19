# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-06-19

Initial release.

### Added
- `lore` skill (`skills/lore/SKILL.md`) — router with iron rules, detection gate, dual CLI/SDK quick-reference tables, concept clarifications, and anti-patterns.
- Reference docs: `concepts.md`, `setup.md`, `cli.md` (full CLI reference), `troubleshooting.md`.
- SDK reference: shared `sdk/model.md` plus per-language pages for Python, JavaScript, C#, and Go.
- Claude Code plugin manifests (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`).
- Validation harness (`scripts/validate_plugin.py`) and CI (`.github/workflows/validate.yml`).
- Project docs: README, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, and issue/PR templates.

### Grounding
- Content grounded against **Lore CLI 0.8.3+201** (verified 2026-06-18). SDK pages grounded against lore-python @ 4f90b7f, lore-js @ 396ad34, lore-dotnet @ a56df73, lore-go @ 91ea1c5.

[0.1.0]: https://github.com/ABostrom/lore-skill/releases/tag/v0.1.0
