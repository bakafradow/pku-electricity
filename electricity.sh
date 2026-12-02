#!/usr/bin/env bash
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
COOKIE_FILE="${1:-$SCRIPT_DIR/cookies.txt}"
CREDENTIALS_FILE="$SCRIPT_DIR/credentials.env"
PYTHON="$SCRIPT_DIR/.venv/bin/python"
BASE_URL="https://xyyelc.pku.edu.cn"

query() {
  local html

  html=$(curl -fsS --compressed \
    --connect-timeout 3 \
    --max-time 8 \
    -b "$COOKIE_FILE" \
    -e "$BASE_URL/index" \
    -A 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:155.0) Gecko/20100101 Firefox/155.0' \
    "$BASE_URL/electricity/remain") || return 2

  printf '%s\n' "$html" | awk '
        /<th[^>]*>(楼栋|楼层|房间|余量\(度\))<\/th>/ {
            key = $0
            gsub(/<[^>]*>/, "", key)
            gsub(/^[[:space:]]+|[[:space:]]+$/, "", key)
            next
        }

        key != "" && /<td>/ {
            value = $0
            gsub(/<[^>]*>/, "", value)
            gsub(/^[[:space:]]+|[[:space:]]+$/, "", value)
            rows[++count] = key ": " value
            key = ""
        }

        END {
            if (count != 4)
                exit 1

            for (i = 1; i <= count; i++)
                print rows[i]
        }
    '
}

login() (
  set -a
  source "$CREDENTIALS_FILE"
  set +a

  "$PYTHON" "$SCRIPT_DIR/login.py" "$COOKIE_FILE"
)

main() {
  local output status

  echo "Querying PKU electricity balance..." >&2

  # Attempt to reuse the existing session.
  if [[ -s "$COOKIE_FILE" ]]; then
    if output=$(query); then
      printf '%s\n' "$output"
      return 0
    else
      status=$?
    fi

    if [[ $status -eq 2 ]]; then
      echo "Electricity query failed: HTTP or network error." >&2
      return 2
    fi
  fi

  # Authenticate when cookies are missing or the session is invalid.
  echo "Refreshing PKU electricity session..." >&2
  login

  # Retry exactly once.
  if output=$(query); then
    printf '%s\n' "$output"
  else
    echo "Electricity query failed after login." >&2
    return 1
  fi
}

main
