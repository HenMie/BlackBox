from __future__ import annotations

import re
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
NGINX_CONF = REPO_ROOT / "nginx.conf"
LOCATION_REGEX = re.compile(r"^\s*location\s+~\s+(?P<pattern>.+?)\s*\{\s*$")
NUMERIC_QUANTIFIER = re.compile(r"\{\d+(?:,\d*)?\}")


def test_nginx_regex_locations_with_numeric_quantifiers_are_quoted():
    """Nginx treats unquoted regex `{8}` as config syntax, not a regex quantifier."""

    unquoted_quantifier_locations: list[str] = []
    for line_number, line in enumerate(NGINX_CONF.read_text().splitlines(), start=1):
        match = LOCATION_REGEX.match(line)
        if not match:
            continue
        pattern = match.group("pattern")
        if NUMERIC_QUANTIFIER.search(pattern) and not pattern.startswith(('"', "'")):
            unquoted_quantifier_locations.append(f"{line_number}: {line.strip()}")

    assert unquoted_quantifier_locations == []
