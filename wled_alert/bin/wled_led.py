#!/usr/bin/env python3
"""
WLED LED custom Splunk alert action handler.

Reads the Splunk alert-action payload from stdin, extracts the
``configuration.color`` parameter, and POSTs the matching RGB preset
to the WLED JSON state endpoint resolved from `wled.conf`.

URL precedence (highest first):
    1. WLED_URL environment variable
    2. local/wled.conf (operator override — gitignored)
    3. default/wled.conf (shipped placeholder)

Pure stdlib — no third-party imports — so this runs unmodified inside
the bundled Python that ships with Splunk.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


PRESETS = {
    "green":  {"seg": [{"col": [[0, 255, 0]]}]},
    "yellow": {"seg": [{"col": [[255, 255, 0]]}]},
    "red":    {"seg": [{"col": [[255, 0, 0]]}]},
    "off":    {"seg": [{"col": [[0, 0, 0]]}]},
}


def _read_conf(path: Path) -> dict:
    """Tiny .conf parser — `key = value` lines, `#` comments, no stanzas needed
    for our single key."""
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "[")):
            continue
        if "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def resolve_wled_url() -> str:
    if os.environ.get("WLED_URL"):
        return os.environ["WLED_URL"].strip()
    app_dir = Path(__file__).resolve().parent.parent
    # local/ overrides default/
    for sub in ("local", "default"):
        cfg = _read_conf(app_dir / sub / "wled.conf")
        if cfg.get("url"):
            return cfg["url"]
    raise RuntimeError(
        "wled_led: no WLED URL configured. "
        "Set the WLED_URL env var, or copy default/wled.conf to local/wled.conf "
        "and set url = http://<your-wled>/json/state"
    )


def main() -> int:
    # Splunk's modular-alert framework invokes the script with `--execute`
    # and writes the JSON payload to stdin. Empty stdin = config-validation
    # probe or similar non-fire invocation — treat as no-op, not failure.
    raw = sys.stdin.read().strip()
    if not raw:
        sys.stderr.write("wled_led: empty stdin (config probe?) — no-op\n")
        return 0

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        sys.stderr.write(
            f"wled_led: malformed stdin JSON: {e}; raw={raw[:200]!r}\n"
        )
        return 2

    config = payload.get("configuration", {}) or {}
    # Splunk normally strips the "param." prefix when building the
    # configuration dict; accept both forms defensively.
    color = str(
        config.get("color")
        or config.get("param.color")
        or "red"
    ).lower().strip()

    if color not in PRESETS:
        sys.stderr.write(
            f"wled_led: unknown color={color!r}; falling back to red. "
            f"Valid colors: {sorted(PRESETS)}\n"
        )
        color = "red"

    try:
        url = resolve_wled_url()
    except RuntimeError as e:
        sys.stderr.write(f"{e}\n")
        return 3

    body = json.dumps(PRESETS[color]).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            r.read()
    except (urllib.error.URLError, urllib.error.HTTPError) as e:
        sys.stderr.write(f"wled_led: POST to {url} failed: {e}\n")
        return 1

    sys.stderr.write(f"wled_led: set color={color} via {url}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
