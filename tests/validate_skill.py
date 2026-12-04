#!/usr/bin/env python3
"""Structural linter for an Agent Skill folder.

Checks what can be checked mechanically, so reviews can focus on judgment:
  - SKILL.md exists and has YAML frontmatter with `name` and `description`
  - `name` matches the folder name and the allowed pattern
  - `description` length limits and trigger-style wording ("Use when ...")
  - every file path mentioned in SKILL.md / references (references/, assets/, examples/, tests/) exists
  - SKILL.md body stays under a word budget (progressive disclosure)
  - JSON files parse; tests/evals.json and tests/trigger_evals.json follow the expected shape

Usage:  python3 tests/validate_skill.py [skill_dir]     (default: parent of this file's folder)
Exit code 0 = pass, 1 = failures. Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PATH_RE = re.compile(r"`((?:references|assets|examples|tests)/[A-Za-z0-9_./-]+)`")
MAX_DESCRIPTION = 1024
MAX_NAME = 64
SKILL_BODY_WORD_BUDGET = 3000


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with '---' frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("frontmatter is not closed with '---'")
    raw, body = text[4:end], text[end + 5:]
    fields: dict[str, str] = {}
    for line in raw.splitlines():
        if line and not line.startswith((" ", "\t", "#")) and ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"')
    return fields, body


def main() -> int:
    root = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent).resolve()
    errors: list[str] = []
    warnings: list[str] = []

    skill = root / "SKILL.md"
    if not skill.is_file():
        print(f"FAIL: {skill} not found")
        return 1
    text = skill.read_text(encoding="utf-8")
    try:
        fm, body = parse_frontmatter(text)
    except ValueError as exc:
        print(f"FAIL: {exc}")
        return 1

    name = fm.get("name", "")
    desc = fm.get("description", "")
    if not name:
        errors.append("frontmatter: missing `name`")
    elif not NAME_RE.match(name) or len(name) > MAX_NAME:
        errors.append(f"frontmatter: invalid name {name!r}")
    elif name != root.name:
        errors.append(f"frontmatter: name {name!r} differs from folder {root.name!r}")
    if not desc:
        errors.append("frontmatter: missing `description`")
    else:
        if len(desc) > MAX_DESCRIPTION:
            errors.append(f"description has {len(desc)} chars (max {MAX_DESCRIPTION})")
        if not re.match(r"^(Use when|Use quando|Usar quando)", desc):
            warnings.append("description should start with a trigger phrase ('Use when ...')")
        if re.search(r"\b(SEMPRE|ALWAYS|MUST)\b", desc):
            warnings.append("description shouts (ALWAYS/SEMPRE/MUST): causes over-triggering")

    words = len(re.findall(r"\S+", body))
    if words > SKILL_BODY_WORD_BUDGET:
        warnings.append(f"SKILL.md body has {words} words (budget {SKILL_BODY_WORD_BUDGET}); move detail to references/")

    scanned = [skill, *sorted((root / "references").glob("*.md"))]
    for md in scanned:
        for rel in PATH_RE.findall(md.read_text(encoding="utf-8")):
            rel = rel.rstrip(".,")
            if "<" in rel or "*" in rel:
                continue
            if not (root / rel).exists():
                errors.append(f"{md.relative_to(root)} references missing file: {rel}")

    for js in root.rglob("*.json"):
        try:
            data = json.loads(js.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{js.relative_to(root)}: invalid JSON ({exc})")
            continue
        if js.name == "evals.json":
            cases = data.get("evals", [])
            if not cases:
                errors.append("tests/evals.json: no evals")
            for case in cases:
                for key in ("id", "prompt", "expectations"):
                    if key not in case:
                        errors.append(f"tests/evals.json: case {case.get('id', '?')} missing {key}")
                if not case.get("expectations"):
                    errors.append(f"tests/evals.json: case {case.get('id', '?')} has no expectations")
        if js.name == "trigger_evals.json":
            pos = [c for c in data if c.get("should_trigger") is True]
            neg = [c for c in data if c.get("should_trigger") is False]
            if len(pos) < 5 or len(neg) < 5:
                errors.append("tests/trigger_evals.json: need >= 5 positive and >= 5 negative queries")

    for w in warnings:
        print(f"WARN: {w}")
    for e in errors:
        print(f"FAIL: {e}")
    print(f"{'PASS' if not errors else 'FAIL'}: {root.name} — {len(errors)} errors, {len(warnings)} warnings, SKILL.md body {words} words")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
