#!/usr/bin/env bash
#
# Amazon Keyword Research - autocomplete harvesting
#
# Usage: research.sh <keyword> [marketplace]
# Marketplace: us (default), uk, de, fr, it, es, jp, ca, au, in, mx, br
#
# Output: one suggestion per line on stdout, plus status notes on stderr.
# Exit codes: 0 = suggestions found, 1 = no suggestions, 2 = usage/network error.
#
# NOTE: this script is intentionally self-contained. Skills are installed one
# directory at a time (`npx skills add ... --skill <name>`), so a shared helper
# outside this directory would not ship with the skill.
#
# Requires: bash >= 3.2 (no associative arrays), curl, python3.

set -uo pipefail

KEYWORD="${1:-}"
MARKETPLACE="${2:-us}"

if [ -z "$KEYWORD" ]; then
  echo "usage: research.sh <keyword> [marketplace]" >&2
  exit 2
fi

# Map marketplace to Amazon domain and marketplace ID.
case "$MARKETPLACE" in
  us) DOMAIN="amazon.com";    MKT="ATVPDKIKX0DER" ;;
  uk) DOMAIN="amazon.co.uk";  MKT="A1F83G8C2ARO7P" ;;
  de) DOMAIN="amazon.de";     MKT="A1PA6795UKMFR9" ;;
  fr) DOMAIN="amazon.fr";     MKT="A13V1IB3VIYZZH" ;;
  it) DOMAIN="amazon.it";     MKT="APJ6JRA9NG5V4" ;;
  es) DOMAIN="amazon.es";     MKT="A1RKKUPIHCS9HS" ;;
  jp) DOMAIN="amazon.co.jp";  MKT="A1VC38T7YXB528" ;;
  ca) DOMAIN="amazon.ca";     MKT="A2EUQ1WTGCTBG2" ;;
  au) DOMAIN="amazon.com.au"; MKT="A39IBJ37TRP1C6" ;;
  in) DOMAIN="amazon.in";     MKT="A21TJRUUN4KGV" ;;
  mx) DOMAIN="amazon.com.mx"; MKT="A1AM78C64UM0Y8" ;;
  br) DOMAIN="amazon.com.br"; MKT="A2Q3Y263D00KWC" ;;
  *)
    echo "error: unknown marketplace '$MARKETPLACE'" >&2
    echo "valid: us uk de fr it es jp ca au in mx br" >&2
    exit 2
    ;;
esac

USER_AGENT="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
DELAY="${KEYWORD_RESEARCH_DELAY:-0.3}"
MAX_TERMS=60

TMP_RESULTS="$(mktemp)"
TMP_BODY="$(mktemp)"
trap 'rm -f "$TMP_RESULTS" "$TMP_BODY"' EXIT

# URL-encode via argv, never by interpolating the keyword into a Python source
# string: an apostrophe in "women's yoga mat" used to raise SyntaxError, and a
# crafted keyword could inject Python.
urlencode() {
  python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$1"
}

REQUESTS=0
FAILURES=0
LAST_STATUS=""

# Fetch suggestions for one prefix. Prints nothing on failure.
fetch_prefix() {
  local term="$1"
  local encoded status

  encoded="$(urlencode "$term")" || return 0
  REQUESTS=$((REQUESTS + 1))

  status="$(curl -sS \
    -o "$TMP_BODY" \
    -w '%{http_code}' \
    -A "$USER_AGENT" \
    -H 'Accept: application/json' \
    --max-time 10 \
    --retry 2 \
    --retry-delay 1 \
    "https://completion.${DOMAIN}/api/2017/suggestions?mid=${MKT}&alias=aps&prefix=${encoded}" \
    2>/dev/null)" || status="000"

  LAST_STATUS="$status"

  if [ "$status" != "200" ]; then
    FAILURES=$((FAILURES + 1))
    return 0
  fi

  python3 - "$TMP_BODY" <<'PY' 2>/dev/null
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8", errors="replace") as fh:
        data = json.load(fh)
except Exception:
    sys.exit(0)
for item in data.get("suggestions", []):
    value = item.get("value")
    if value:
        print(value)
PY

  # Be a good citizen and avoid getting throttled.
  sleep "$DELAY"
}

{
  fetch_prefix "$KEYWORD"
  for prefix in "best " "cheap " "top "; do
    fetch_prefix "${prefix}${KEYWORD}"
  done
  for letter in a b c d e f g h i j k l m n o p q r s t u v w x y z; do
    fetch_prefix "${KEYWORD} ${letter}"
  done
} >"$TMP_RESULTS"

# De-duplicate and cap the output.
SORTED="$(sort -u "$TMP_RESULTS" | head -n "$MAX_TERMS")"
COUNT=0
if [ -n "$SORTED" ]; then
  COUNT="$(printf '%s\n' "$SORTED" | wc -l | tr -d ' ')"
fi

echo "=== Amazon Keyword Research ===" >&2
echo "Keyword: $KEYWORD" >&2
echo "Marketplace: $MARKETPLACE ($DOMAIN)" >&2
echo "Requests: $REQUESTS, failed: $FAILURES" >&2
echo "Suggestions: $COUNT" >&2
echo "" >&2

if [ -n "$SORTED" ]; then
  printf '%s\n' "$SORTED"
fi

if [ "$COUNT" -eq 0 ]; then
  if [ "$FAILURES" -eq "$REQUESTS" ] && [ "$REQUESTS" -gt 0 ]; then
    echo "error: every request failed (last HTTP status: $LAST_STATUS)." >&2
    echo "Amazon may be blocking this client or the network is unavailable." >&2
    exit 2
  fi
  echo "warning: no suggestions returned; the keyword may be too obscure." >&2
  exit 1
fi

if [ "$FAILURES" -gt 0 ]; then
  echo "warning: $FAILURES of $REQUESTS requests failed (last HTTP status: $LAST_STATUS)." >&2
fi

exit 0
