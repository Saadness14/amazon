"""Static and behavioural checks for the three shell scripts.

These run without network access: they assert on exit codes, argument
handling, and source-level properties that encode the bugs we fixed.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

SCRIPTS = {
    "research": REPO_ROOT / "amazon-keyword-research" / "scripts" / "research.sh",
    "listing": REPO_ROOT / "amazon-listing-optimization" / "scripts" / "fetch-listing.sh",
    "competitor": REPO_ROOT / "amazon-ppc-campaign" / "scripts" / "fetch-competitor.sh",
}

ALL = list(SCRIPTS.values())


def run(path: Path, *args, env=None, timeout=30):
    merged = dict(os.environ)
    merged.setdefault("KEYWORD_RESEARCH_DELAY", "0")
    if env:
        merged.update(env)
    return subprocess.run(
        ["bash", str(path), *args],
        capture_output=True,
        text=True,
        env=merged,
        timeout=timeout,
    )


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.parent.parent.name)
def test_scripts_parse(path):
    result = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.parent.parent.name)
def test_scripts_are_executable(path):
    assert path.stat().st_mode & 0o111, f"{path} is not executable"


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.parent.parent.name)
def test_scripts_use_uno_pipefail(path):
    text = path.read_text()
    assert "set -uo pipefail" in text


def _code_lines(path: Path):
    """Yield non-comment lines, so prose about a bug is not read as the bug."""
    for line in path.read_text().splitlines():
        if line.lstrip().startswith("#"):
            continue
        yield line


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.parent.parent.name)
def test_scripts_are_bash32_compatible(path):
    """macOS still ships bash 3.2, which has no associative arrays."""
    offenders = [ln for ln in _code_lines(path) if "declare -A" in ln]
    assert not offenders, f"associative array usage: {offenders}"


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.parent.parent.name)
def test_no_keyword_interpolation_into_python_source(path):
    """Regression: an apostrophe in the keyword used to raise SyntaxError,
    and a crafted keyword could inject arbitrary Python."""
    text = path.read_text()
    assert "quote('$" not in text, "keyword is interpolated into a Python string literal"


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.parent.parent.name)
def test_usage_error_exits_2(path):
    result = run(path)
    assert result.returncode == 2
    assert "usage" in result.stderr.lower()


@pytest.mark.parametrize(
    "key", ["listing", "competitor"]
)
def test_bad_marketplace_exits_2(key):
    result = run(SCRIPTS[key], "B08N5WRWNW", "zz")
    assert result.returncode == 2
    assert "unknown marketplace" in result.stderr


@pytest.mark.parametrize("key", ["listing", "competitor"])
def test_fetch_scripts_detect_bot_check_pages(key):
    text = SCRIPTS[key].read_text()
    assert "validateCaptcha" in text
    assert "Robot Check" in text


@pytest.mark.parametrize("key", ["listing", "competitor"])
def test_fetch_scripts_check_http_status(key):
    text = SCRIPTS[key].read_text()
    assert "%{http_code}" in text
    assert "--retry" in text


@pytest.mark.parametrize("key", ["listing", "competitor"])
def test_fetch_scripts_pass_a_user_agent(key):
    assert "-A " in SCRIPTS[key].read_text()


def _marketplace_block(text: str) -> str:
    """Extract the `case "$MP" in ... esac` domain mapping block."""
    match = re.search(r'case "\$MP" in\n(.*?)\n\s*esac', text, re.DOTALL)
    assert match, "could not find the marketplace case block"
    return match.group(1)


def test_duplicated_marketplace_maps_stay_in_sync():
    """The two fetch scripts cannot share a library (skills install per
    directory), so guard the duplication with a test instead."""
    listing = _marketplace_block(SCRIPTS["listing"].read_text())
    competitor = _marketplace_block(SCRIPTS["competitor"].read_text())
    assert listing == competitor, (
        "the marketplace domain maps in fetch-listing.sh and "
        "fetch-competitor.sh have drifted apart"
    )


def test_research_does_not_fail_silently_on_network_error():
    """Regression: it used to print 'Data collection complete' and exit 0."""
    result = run(SCRIPTS["research"], "portable blender", "us", timeout=180)
    if result.returncode == 0:
        # Network available: it must have actually produced suggestions.
        assert result.stdout.strip()
    else:
        assert result.returncode == 2
        assert "every request failed" in result.stderr
        assert "Data collection complete" not in result.stdout


def test_research_handles_apostrophe_keyword():
    """Regression: "women's yoga mat" used to raise a Python SyntaxError."""
    result = run(SCRIPTS["research"], "women's yoga mat", "us", timeout=180)
    assert "SyntaxError" not in result.stderr
    assert "SyntaxError" not in result.stdout
