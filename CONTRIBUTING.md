# Contributing to lore-skill

Thank you for your interest in improving this plugin. This document explains the project's norms and how to contribute effectively.

---

## Grounding philosophy

Every command, flag, API method, and behavioural claim in the skill content must be grounded against a real Lore installation or SDK source. This is the project's single most important rule.

- **Grounded claim** — you ran the command, read the `--help` output, or read the SDK source and confirmed the behaviour.
- **Unverifiable claim** — you cannot confirm it directly. Mark it `<!-- UNVERIFIED -->` inline so it is visible to reviewers and surfaced by the validator.
- **Never invent** — do not document flags, methods, or behaviour that you have not verified. Pre-1.0 Lore changes frequently; invented documentation misleads users and is harder to fix than a gap.

If you are uncertain about something, leave a comment or open an issue rather than guessing.

---

## Lore version targeting

The skill targets a specific Lore CLI version, recorded in the version stamp in `README.md`:

> **Lore CLI 0.8.3+201** (verified 2026-06-18). SDK commits: lore-python @ 4f90b7f, lore-js @ 396ad34, lore-dotnet @ a56df73, lore-go @ 91ea1c5.

If your PR updates skill content for a newer Lore version, please:

1. Update the version stamp in `README.md` to reflect the new version and date.
2. Re-ground all affected claims against the new install (re-run `lore <cmd> --help`, re-read changed SDK source).
3. Remove or update any `<!-- UNVERIFIED -->` markers that your re-grounding resolves.
4. Note the Lore version you tested against in the PR description (see the pull request template).

---

## Running the validator locally

The validation harness is a stdlib-only Python script. Run it from the repository root:

```sh
python scripts/validate_plugin.py
```

It checks:

- Plugin and marketplace manifests are well-formed.
- Every `SKILL.md` has valid frontmatter (`name:` and `description:` fields).
- No author-only or internal material has leaked into shipped files.
- All `reference/...md` links in skill docs resolve to real files on disk.
- `UNVERIFIED` markers are counted and reported as warnings (they do not fail the run).

The same script runs in CI via `.github/workflows/validate.yml`. Your PR must pass the validator before it can be merged.

---

## Commit and PR flow

1. Fork the repository and create a feature branch from `master`.
2. Make your changes. Keep commits focused — one logical change per commit is easier to review.
3. Run `python scripts/validate_plugin.py` and confirm it passes.
4. Open a pull request against `master` using the pull request template. Fill in the grounding section.
5. A maintainer will review the PR, focusing on accuracy, grounding, and whether the validator still passes.

---

## What not to change

- Do not modify the skill content (`skills/lore/`) unless you have re-grounded the affected sections.
- Do not add references to internal grounding sources or reference directories in any shipped file.
- Do not lower the bar on the grounding philosophy — unverified content that ships as fact is the main failure mode this project guards against.

---

## Questions

Open a GitHub issue if you have questions about contributing or are unsure whether a change is in scope.
