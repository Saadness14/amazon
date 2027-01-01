#!/usr/bin/env bash
#
# Amazon Listing Fetcher - extracts listing data from an Amazon product page
#
# Usage: fetch-listing.sh <ASIN> [marketplace]
# Marketplace: us (default), uk, de, fr, it, es, jp, ca, au, in, mx, br
#
# Exit codes: 0 = parsed, 1 = page could not be fetched or was blocked,
#             2 = usage error.
#
# NOTE: intentionally self-contained. Skills are installed one directory at a
# time, so a shared helper outside this directory would not ship with it.
#
# Requires: bash >= 3.2. This deliberately uses a `case` statement rather than
# `declare -A`: macOS ships bash 3.2 as /bin/bash, where associative arrays
# do not exist and this script used to die with `declare: -A: invalid option`.

set -uo pipefail

ASIN="${1:-}"
MP="${2:-us}"

if [ -z "$ASIN" ]; then
  echo "usage: fetch-listing.sh <ASIN> [marketplace]" >&2
  exit 2
fi

case "$MP" in
  us) DOMAIN="www.amazon.com" ;;
  uk) DOMAIN="www.amazon.co.uk" ;;
  de) DOMAIN="www.amazon.de" ;;
  fr) DOMAIN="www.amazon.fr" ;;
  it) DOMAIN="www.amazon.it" ;;
  es) DOMAIN="www.amazon.es" ;;
  jp) DOMAIN="www.amazon.co.jp" ;;
  ca) DOMAIN="www.amazon.ca" ;;
  au) DOMAIN="www.amazon.com.au" ;;
  in) DOMAIN="www.amazon.in" ;;
  mx) DOMAIN="www.amazon.com.mx" ;;
  br) DOMAIN="www.amazon.com.br" ;;
  *)
    echo "error: unknown marketplace '$MP'" >&2
    echo "valid: us uk de fr it es jp ca au in mx br" >&2
    exit 2
    ;;
esac

# Request the listing in the local language; a German listing fetched with an
# English Accept-Language header returns different title and copy text.
case "$MP" in
  de) LANG_HEADER="de-DE,de;q=0.9" ;;
  fr) LANG_HEADER="fr-FR,fr;q=0.9" ;;
  it) LANG_HEADER="it-IT,it;q=0.9" ;;
  es) LANG_HEADER="es-ES,es;q=0.9" ;;
  jp) LANG_HEADER="ja-JP,ja;q=0.9" ;;
  br) LANG_HEADER="pt-BR,pt;q=0.9" ;;
  mx) LANG_HEADER="es-MX,es;q=0.9" ;;
  in) LANG_HEADER="en-IN,en;q=0.9" ;;
  *)  LANG_HEADER="en-US,en;q=0.9" ;;
esac

USER_AGENT="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
URL="https://${DOMAIN}/dp/${ASIN}"

TMP_PAGE="$(mktemp)"
trap 'rm -f "$TMP_PAGE"' EXIT

STATUS="$(curl -sSL \
  -o "$TMP_PAGE" \
  -w '%{http_code}' \
  -A "$USER_AGENT" \
  -H "Accept-Language: ${LANG_HEADER}" \
  -H 'Accept: text/html,application/xhtml+xml' \
  --max-time 20 \
  --retry 2 \
  --retry-delay 2 \
  "$URL" 2>/dev/null)" || STATUS="000"

if [ "$STATUS" != "200" ]; then
  echo "ERROR: HTTP $STATUS fetching $URL" >&2
  exit 1
fi

if [ ! -s "$TMP_PAGE" ]; then
  echo "ERROR: empty response for $URL" >&2
  exit 1
fi

# A non-200 is not the only failure mode: Amazon serves a 200 bot-check page.
if grep -qE 'api-services-support@amazon\.com|Enter the characters you see below|Robot Check|validateCaptcha' "$TMP_PAGE"; then
  echo "ERROR: Amazon served a bot-check page instead of the listing." >&2
  echo "Retry later, slow down, or use a data source with a supported API." >&2
  exit 1
fi

PAGE="$TMP_PAGE"

echo "=== LISTING DATA FOR $ASIN ($MP) ==="
echo "URL: $URL"
echo ""

echo "=== TITLE ==="
grep -o 'productTitle"[^>]*>[^<]*' "$PAGE" | sed 's/productTitle"[^>]*>//;s/^[[:space:]]*//;s/[[:space:]]*$//' | head -1
echo ""

echo "=== BRAND ==="
grep -o 'bylineInfo"[^>]*>[^<]*' "$PAGE" | sed 's/bylineInfo"[^>]*>//;s/^[[:space:]]*Visit the //;s/ Store$//' | head -1
echo ""

echo "=== PRICE ==="
grep -o '<span class="a-offscreen">[^<]*</span>' "$PAGE" | head -1 | sed 's/<[^>]*>//g'
echo ""

echo "=== RATING ==="
grep -o '[0-9]\.[0-9] out of 5 stars' "$PAGE" | head -1
echo ""

echo "=== REVIEW COUNT ==="
grep -o 'acrCustomerReviewText"[^>]*>[^<]*' "$PAGE" | sed 's/acrCustomerReviewText"[^>]*>//' | head -1
echo ""

echo "=== BULLET POINTS ==="
grep -o 'a-list-item">[A-Z][^<]\{15,\}' "$PAGE" | sed 's/a-list-item">//' | head -10
echo ""

echo "=== DESCRIPTION ==="
grep -o 'productDescription"[^>]*>.*</div>' "$PAGE" | head -1 | sed 's/<[^>]*>//g;s/^[[:space:]]*//;s/[[:space:]]*$//' | head -5
echo ""

echo "=== IMAGE COUNT ==="
IMG_COUNT="$(grep -o '"hiRes":"https://[^"]*"' "$PAGE" | wc -l | tr -d ' ')"
echo "$IMG_COUNT main images"
echo ""

echo "=== A+ CONTENT ==="
if grep -q 'aplus-v2\|a-plus-content\|aplusPageWidget' "$PAGE"; then
  echo "YES - A+ Content detected"
else
  echo "NO - No A+ Content found"
fi
echo ""

echo "=== BEST SELLERS RANK ==="
grep -o '#[0-9,]* in [^<]*' "$PAGE" | head -3
echo ""

echo "=== CATEGORY ==="
grep -o 'a-link-normal a-color-tertiary"[^>]*>[^<]*' "$PAGE" | sed 's/.*>//;s/^[[:space:]]*//;s/[[:space:]]*$//' | head -5
echo ""

echo "=== DATE FIRST AVAILABLE ==="
grep -o 'Date First Available[^<]*' "$PAGE" | sed 's/Date First Available//;s/[^A-Za-z0-9, ]//g;s/^[[:space:]]*//;s/[[:space:]]*$//' | head -1
echo ""

echo "=== END ==="
