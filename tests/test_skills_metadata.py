"""Consistency checks for skill metadata and README coverage.

These are cheap guards against the drift the repo had accumulated: two skills
with a different frontmatter schema, two `_meta.json` files in two different
shapes, and 20 skill directories missing from the README.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIRS = sorted(
    p for p in REPO_ROOT.iterdir()
    if p.is_dir() and (p / "SKILL.md").is_file()
)


def parse_frontmatter(text: str) -> dict:
    """Minimal top-level `key: value` frontmatter parser (no PyYAML needed)."""
    if not text.startswith("---"):
        raise AssertionError("SKILL.md does not start with a frontmatter delimiter")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise AssertionError("unterminated frontmatter block")
    block = parts[1]

    data = {}
    for line in block.splitlines():
        # Only top-level keys: no leading whitespace.
        if not line or line[0].isspace():
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def test_there_are_skills():
    assert len(SKILL_DIRS) >= 50


@pytest.mark.parametrize("skill", SKILL_DIRS, ids=lambda p: p.name)
def test_frontmatter_has_top_level_name_and_description(skill):
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    meta = parse_frontmatter(text)
    assert "name" in meta, f"{skill.name}: frontmatter has no top-level `name:`"
    assert "description" in meta, f"{skill.name}: frontmatter has no top-level `description:`"
    assert meta["name"], f"{skill.name}: `name:` is empty"
    assert meta["description"], f"{skill.name}: `description:` is empty"


@pytest.mark.parametrize("skill", SKILL_DIRS, ids=lambda p: p.name)
def test_frontmatter_name_matches_directory(skill):
    meta = parse_frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))
    assert meta["name"] == skill.name, (
        f"{skill.name}: frontmatter name is {meta['name']!r}"
    )


@pytest.mark.parametrize("skill", SKILL_DIRS, ids=lambda p: p.name)
def test_description_is_a_useful_length(skill):
    """The description is the routing signal for skill selection."""
    meta = parse_frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))
    length = len(meta["description"])
    assert 60 <= length <= 1024, (
        f"{skill.name}: description is {length} chars; keep it between 60 and "
        "1024 so it survives frontmatter parsers and stays useful for routing"
    )


def test_meta_json_files_share_one_schema():
    files = sorted(REPO_ROOT.glob("*/_meta.json"))
    if not files:
        pytest.skip("no _meta.json files present")

    schemas = set()
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict), f"{path} is not a JSON object"
        schemas.add(frozenset(data))
    assert len(schemas) == 1, (
        f"_meta.json uses {len(schemas)} different key sets: {schemas}"
    )


def test_every_meta_json_has_name_and_version():
    for path in sorted(REPO_ROOT.glob("*/_meta.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert "version" in data, f"{path} has no `version`"
        assert "name" in data, f"{path} has no `name`"
        assert data["name"] == path.parent.name, (
            f"{path}: name {data['name']!r} != directory {path.parent.name!r}"
        )


README = REPO_ROOT / "README.md"


def test_readme_exists():
    assert README.is_file()


def test_readme_links_every_skill():
    """Regression: 20 skill directories were completely undocumented."""
    readme = README.read_text(encoding="utf-8")
    missing = [s.name for s in SKILL_DIRS if f"](./{s.name})" not in readme]
    assert not missing, f"skills present in the repo but not linked from README: {missing}"


def test_readme_skill_count_matches_repo():
    readme = README.read_text(encoding="utf-8")
    claimed = re.findall(r"skills-(\d+)-", readme)
    claimed += re.findall(r"\*\*(\d+) free AI agent skills", readme)
    assert claimed, "could not find a skill count claim in the README"
    numbers = {int(value) for value in claimed}
    assert numbers == {len(SKILL_DIRS)}, (
        f"README claims {numbers} skills but the repo has {len(SKILL_DIRS)}"
    )


def test_readme_section_counts_match_rows():
    """Each '### ... (N skills)' heading must be followed by N table rows."""
    readme = README.read_text(encoding="utf-8")
    problems = []
    current = None
    claimed = 0
    rows = 0

    def check():
        if current is not None and claimed != rows:
            problems.append(f"{current!r} claims {claimed} skills but lists {rows}")

    for line in readme.splitlines():
        heading = re.match(r"^### .*\((\d+) skills?\)\s*$", line)
        if heading:
            check()
            current = line.strip()
            claimed = int(heading.group(1))
            rows = 0
            continue
        if line.startswith("| [") and current is not None:
            rows += 1
        elif line.startswith("### ") and current is not None:
            check()
            current = None

    check()
    assert not problems, "; ".join(problems)
