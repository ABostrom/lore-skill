#!/usr/bin/env python3
"""Validate that the Lore Claude Code plugin repo is well-formed.

Stdlib-only, cross-platform (Windows + Linux). Exits non-zero on any FAIL.

Checks performed:
  1. .claude-plugin/plugin.json parses and has required keys.
  2. .claude-plugin/marketplace.json parses and has required keys.
  3. Every SKILL.md under skills/ has YAML frontmatter with name: and description:.
  4. No grounding leakage: no shipped file under skills/ mentions the author-only
     gitignored dirs (_grounding / _reference-lore).
  5. Link integrity: every relative reference/...md path mentioned in any
     skills/lore/**/*.md resolves to a file on disk.
  6. UNVERIFIED markers are counted and reported as a WARNING (never a failure).

Run from the repo root:  python scripts/validate_plugin.py
"""

import json
import os
import re
import sys

# Try to use PyYAML if present, but never require it.
try:
    import yaml  # type: ignore
    _HAVE_YAML = True
except Exception:  # pragma: no cover - optional dependency
    yaml = None
    _HAVE_YAML = False


def repo_root():
    """Repo root = parent of the scripts/ dir holding this file."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


ROOT = repo_root()
SKILLS_DIR = os.path.join(ROOT, "skills")

# Forbidden author-only directory markers that must never ship inside skills/.
LEAK_MARKERS = ("_grounding", "_reference-lore")

# Matches relative reference paths like reference/cli.md or reference/sdk/python.md
REF_LINK_RE = re.compile(r"reference/[A-Za-z0-9_./-]+\.md")


class Reporter:
    def __init__(self):
        self.passes = 0
        self.failures = []   # list of strings
        self.warnings = []   # list of strings

    def ok(self, msg):
        self.passes += 1
        print("  PASS: " + msg)

    def fail(self, msg):
        self.failures.append(msg)
        print("  FAIL: " + msg)

    def warn(self, msg):
        self.warnings.append(msg)
        print("  WARN: " + msg)


def walk_files(base, suffix=None):
    """Yield absolute paths under base, optionally filtered by suffix."""
    if not os.path.isdir(base):
        return
    for dirpath, _dirnames, filenames in os.walk(base):
        for fn in filenames:
            if suffix is None or fn.lower().endswith(suffix):
                yield os.path.join(dirpath, fn)


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def relpath(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def load_json(path):
    """Return (data, error_str)."""
    if not os.path.isfile(path):
        return None, "file does not exist"
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh), None
    except (OSError, ValueError) as exc:
        return None, str(exc)


def check_plugin_json(rep):
    print("[1] .claude-plugin/plugin.json")
    path = os.path.join(ROOT, ".claude-plugin", "plugin.json")
    data, err = load_json(path)
    if err is not None:
        rep.fail("plugin.json: " + err)
        return
    if not isinstance(data, dict):
        rep.fail("plugin.json: top-level value is not a JSON object")
        return
    if data.get("name"):
        rep.ok("plugin.json parses and has 'name'")
    else:
        rep.fail("plugin.json: missing required key 'name'")


def check_marketplace_json(rep):
    print("[2] .claude-plugin/marketplace.json")
    path = os.path.join(ROOT, ".claude-plugin", "marketplace.json")
    data, err = load_json(path)
    if err is not None:
        rep.fail("marketplace.json: " + err)
        return
    if not isinstance(data, dict):
        rep.fail("marketplace.json: top-level value is not a JSON object")
        return

    problems = []
    if not data.get("name"):
        problems.append("missing 'name'")
    owner = data.get("owner")
    if not isinstance(owner, dict) or not owner.get("name"):
        problems.append("missing 'owner.name'")
    plugins = data.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        problems.append("missing or empty 'plugins[]'")
    else:
        for i, plug in enumerate(plugins):
            if not isinstance(plug, dict):
                problems.append("plugins[%d] is not an object" % i)
                continue
            if not plug.get("name"):
                problems.append("plugins[%d] missing 'name'" % i)
            if not plug.get("source"):
                problems.append("plugins[%d] missing 'source'" % i)

    if problems:
        rep.fail("marketplace.json: " + "; ".join(problems))
    else:
        rep.ok("marketplace.json parses and has name, owner.name, plugins[].name+source")


def extract_frontmatter(text):
    """Return the YAML frontmatter block (without --- fences) or None."""
    # Tolerate a leading BOM / whitespace.
    stripped = text.lstrip("﻿")
    if not stripped.startswith("---"):
        return None
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", stripped, re.DOTALL)
    if not m:
        return None
    return m.group(1)


def frontmatter_has_keys(block, keys):
    """Return list of missing keys, using yaml if available else regex."""
    missing = []
    if _HAVE_YAML:
        try:
            data = yaml.safe_load(block)
        except Exception:
            data = None
        if isinstance(data, dict):
            for k in keys:
                v = data.get(k)
                if v is None or (isinstance(v, str) and not v.strip()):
                    missing.append(k)
            return missing
        # fall through to regex if yaml didn't yield a mapping
    for k in keys:
        if not re.search(r"(?m)^%s\s*:\s*\S" % re.escape(k), block):
            missing.append(k)
    return missing


def check_skill_frontmatter(rep):
    print("[3] SKILL.md frontmatter (name + description)")
    skill_files = sorted(
        p for p in walk_files(SKILLS_DIR, ".md")
        if os.path.basename(p) == "SKILL.md"
    )
    if not skill_files:
        rep.fail("no SKILL.md found under skills/")
        return
    all_ok = True
    for path in skill_files:
        block = extract_frontmatter(read_text(path))
        if block is None:
            rep.fail("%s: missing YAML frontmatter (--- block)" % relpath(path))
            all_ok = False
            continue
        missing = frontmatter_has_keys(block, ["name", "description"])
        if missing:
            rep.fail("%s: frontmatter missing %s" % (relpath(path), ", ".join(missing)))
            all_ok = False
    if all_ok:
        via = "yaml" if _HAVE_YAML else "regex"
        rep.ok("%d SKILL.md file(s) have name + description (%s check)"
               % (len(skill_files), via))


def check_grounding_leak(rep):
    print("[4] No grounding leakage under skills/")
    offenders = []
    for path in walk_files(SKILLS_DIR):
        # Only inspect text-ish files; binary read with replace is harmless anyway.
        try:
            text = read_text(path)
        except OSError:
            continue
        hits = [m for m in LEAK_MARKERS if m in text]
        if hits:
            offenders.append((relpath(path), hits))
    if offenders:
        for rel, hits in offenders:
            rep.fail("%s contains forbidden marker(s): %s" % (rel, ", ".join(hits)))
    else:
        rep.ok("no '%s' strings in shipped skills/ files" % "' / '".join(LEAK_MARKERS))


def check_link_integrity(rep):
    print("[5] Link integrity (reference/...md targets exist)")
    lore_dir = os.path.join(SKILLS_DIR, "lore")
    md_files = sorted(walk_files(lore_dir, ".md"))
    dangling = []   # (source_rel, link, resolved_rel)
    checked = 0
    for path in md_files:
        text = read_text(path)
        base = os.path.dirname(path)
        for link in set(REF_LINK_RE.findall(text)):
            checked += 1
            # Resolve relative to the file's own directory first (skill-relative),
            # then fall back to the skill root (skills/lore/).
            cand1 = os.path.normpath(os.path.join(base, link))
            cand2 = os.path.normpath(os.path.join(lore_dir, link))
            if os.path.isfile(cand1) or os.path.isfile(cand2):
                continue
            dangling.append((relpath(path), link))
    if dangling:
        for src, link in dangling:
            rep.fail("%s references missing file: %s" % (src, link))
    else:
        rep.ok("all %d reference link(s) across %d md file(s) resolve"
               % (checked, len(md_files)))


def check_unverified(rep):
    print("[6] UNVERIFIED markers (informational warning)")
    total = 0
    files = []
    for path in walk_files(SKILLS_DIR, ".md"):
        text = read_text(path)
        n = text.count("UNVERIFIED")
        if n:
            total += n
            files.append((relpath(path), n))
    if total:
        rep.warn("found %d UNVERIFIED marker(s) in %d file(s):" % (total, len(files)))
        for rel, n in sorted(files):
            print("        - %s (%d)" % (rel, n))
    else:
        print("  (none found)")


def main():
    print("Validating Lore plugin repo at: %s" % ROOT)
    if not _HAVE_YAML:
        print("(PyYAML not installed; using regex frontmatter check)")
    print("")

    rep = Reporter()
    check_plugin_json(rep)
    check_marketplace_json(rep)
    check_skill_frontmatter(rep)
    check_grounding_leak(rep)
    check_link_integrity(rep)
    check_unverified(rep)

    print("")
    print("=" * 60)
    if rep.warnings:
        print("WARNINGS: %d (see above; not fatal)" % len(rep.warnings))
    if rep.failures:
        print("FAIL: %d check(s) failed:" % len(rep.failures))
        for f in rep.failures:
            print("  - " + f)
        return 1
    print("PASS: %d checks" % rep.passes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
