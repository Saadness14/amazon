# Contributing

Thanks for helping improve these skills. This repo is plain markdown plus a
handful of Python and shell scripts, so the bar to contribute is low — but the
scripts are meant to be run unattended by AI agents, which means a wrong number
is worse than a missing feature.

## Quick start

```bash
git clone https://github.com/nexscope-ai/Amazon-Skills.git
cd Amazon-Skills

pip install pytest pyflakes      # or: pip install --break-system-packages ...
python -m pytest tests/ -q
```

Optional but recommended:

```bash
sudo apt-get install shellcheck
shellcheck --severity=warning */scripts/*.sh
```

## Repository layout

```
amazon-<skill-name>/
  SKILL.md            # required: frontmatter + instructions
  scripts/            # optional: executable helpers
  _meta.json          # optional: publish metadata
tests/                # pytest suite covering scripts, metadata and README
.github/workflows/    # CI: tests, shellcheck, metadata, rate-card freshness
```

## Adding a skill

1. Create `amazon-<name>/SKILL.md`.
2. Add it to the correct section of the README **and** update that section's
   `(N skills)` count. `tests/test_skills_metadata.py` fails if the README and
   the directory listing disagree, so this is checked for you.
3. Run `python -m pytest tests/test_skills_metadata.py -q`.

### Frontmatter

Use top-level `name` and `description`. Nothing else is required.

```yaml
---
name: amazon-my-skill
version: 1.0.0
description: "One or two sentences on what the skill does, what inputs it takes, and what makes it distinct."
platform: amazon
lang: en
---

# My Skill

...
```

Rules enforced by CI:

- The first line must be `---` and the block must be closed.
- `name` must equal the directory name.
- `description` must be present and between 60 and 1024 characters.

Why the description matters: it is the routing signal an agent uses to decide
whether to load your skill. A vague or very short description means the skill
gets skipped in favour of a more explicit one. Lead with the capability, then
the inputs, then the differentiator.

If you need nested metadata, put it under `metadata:` — do not replace the
top-level keys with a vendor-specific block. Two skills used to ship a
`nexscope:` block with no top-level `name`, which meant any loader reading
`name` silently failed to register them.

### `_meta.json` (optional)

If you add one, it must use the shared schema, and `name` must match the
directory:

```json
{
  "name": "amazon-my-skill",
  "ownerId": "nexscope-ai",
  "version": "1.0.0",
  "publishedAt": null
}
```

## Writing scripts

Skills are installed **one directory at a time** (`npx skills add ... --skill
<name>`), so a script cannot import a shared helper from elsewhere in the repo.
Duplication between skill scripts is deliberate; where two scripts must stay in
sync, there is a test asserting it (see
`test_duplicated_marketplace_maps_stay_in_sync`).

### Python

- Target Python 3.10+. 3.9 reached end-of-life in October 2025 and is no
  longer available on `ubuntu-latest`, so it cannot be tested in CI; the
  matrix covers 3.10 through 3.13.
- **Validate input and fail loudly.** A calculator that silently substitutes a
  demo product for an unparseable payload is worse than one that crashes. Use
  exit code `2` for bad input, `1` for "computed but with caveats", `0` for a
  clean run.
- **Reject unknown fields** instead of ignoring them, so a typo cannot quietly
  become a default.
- **Never divide by zero into a plausible-looking zero.** Reject the input.
- Put every assumption you could not model into a `warnings` list and show it in
  the report.
- Add a test that pins any hard-coded rate to the published source row.

### Shell

- Use `#!/usr/bin/env bash` and `set -uo pipefail`.
- **Stay bash 3.2 compatible.** macOS still ships bash 3.2 as `/bin/bash`, where
  `declare -A` does not exist. Use `case` statements.
- **Never interpolate user input into a `python3 -c "..."` source string.**
  An apostrophe — as in `women's yoga mat` — breaks it, and a crafted value can
  execute arbitrary code. Pass values as argv instead:

  ```bash
  # wrong
  python3 -c "import urllib.parse; print(urllib.parse.quote('$KEYWORD'))"
  # right
  python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$KEYWORD"
  ```

- Check the HTTP status code; do not treat a non-empty error page as success.
- Detect bot-check pages (`validateCaptcha`, "Robot Check") and exit non-zero.
- Write data to stdout and status/diagnostics to stderr.
- Add `--retry`, a timeout, and a short delay between requests.

## Refreshing rate data

Amazon revises US fulfillment fees each January, with additional changes around
mid-April and mid-October. When that happens:

1. Update `RATE_CARDS` and `RATE_CARD_AS_OF` in
   `amazon-fba-calculator/scripts/calculator.py`.
2. Update the pinned values in `tests/test_fba_calculator.py`, citing the new
   published row in the test name or docstring.
3. Add a `CHANGELOG.md` entry.
4. Run the full suite.

CI emits a warning when the bundled FBA card is more than 400 days old.

For `tariff-calculator-amazon`, update `RATES_AS_OF` and the duty tables, and
remember that `hs_lookup.py` is the **single** source of truth for Section 301 —
do not re-declare that table in `calculator.py`.

## Pull requests

- One logical change per PR.
- Include a test for any bug fix. The suite is fast; there is no reason not to.
- Describe the user-visible effect, not just the diff.
- If you change a documented CLI, update the matching `SKILL.md` in the same PR.

## Reporting problems

Open an issue with the command you ran, the input payload, the output you got,
and the output you expected. For anything security-related, follow
[SECURITY.md](./SECURITY.md) instead of opening a public issue.

## License

By contributing you agree your work is released under the MIT license in
[LICENSE](./LICENSE).
