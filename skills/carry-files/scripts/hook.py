#!/usr/bin/env python3
"""Thin hook wrapper for carry-files."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from carry import main  # noqa: E402

EVENT_MAP = {
    "session-start": "hook-session-start",
    "post-tool-use": "hook-post-tool-use",
    "stop": "hook-stop",
    "pre-compact": "hook-pre-compact",
}


if __name__ == "__main__":
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    command = EVENT_MAP.get(event)
    if not command:
        raise SystemExit(0)
    raise SystemExit(main([command]))
