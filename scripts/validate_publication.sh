#!/usr/bin/env bash
# Fail closed on the committed feed; never regenerate it during validation.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 scripts/render_homepage.py --check
python3 -m unittest discover -s tests -v
python3 tests/check_static_http.py
node tests/check_section_filters.js
