#!/usr/bin/env bash
# Run from a runner outside the production server. Do not bypass TLS verification.
set -euo pipefail

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

fetch() {
  local url="$1" out="$2"
  local result
  result=$(curl --silent --show-error --fail --retry-all-errors --retry 4 --retry-delay 3 \
    --connect-timeout 10 --max-time 25 --compressed -o "$out" \
    -w '%{http_code}' "$url") || return 1
  [[ "$result" == 200 ]] || { echo "Unexpected status $result for $url" >&2; return 1; }
}

fetch https://www.boyarkray.ru/ "$tmp/home"
grep -qi '<html' "$tmp/home"
grep -qi 'Боярский' "$tmp/home"
fetch https://www.boyarkray.ru/health "$tmp/health"
python3 - "$tmp/health" <<'PY'
import json
import sys
with open(sys.argv[1]) as f:
    if json.load(f).get("status") != "ok":
        raise SystemExit("Unexpected health response")
PY

# Check the path is kept when redirecting to www, not only the homepage.
redirect=$(curl --silent --show-error --fail --retry-all-errors --retry 4 --retry-delay 3 \
  --connect-timeout 10 --max-time 25 -o /dev/null \
  -w '%{http_code} %{redirect_url}' https://boyarkray.ru/health)
case "$redirect" in
  '301 https://www.boyarkray.ru/health'|'308 https://www.boyarkray.ru/health') ;;
  *) echo "Unexpected apex redirect: $redirect" >&2; exit 1 ;;
esac
echo "Boyarkray public HTTPS checks passed"
