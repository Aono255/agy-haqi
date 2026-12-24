#!/usr/bin/env python3
"""Persistent state manager for the Antigravity haqi (哈气 / 棘背龙形态) plugin."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

STATE_ENV_VAR = "HAQI_STATE_FILE"


def get_state_path() -> Path:
    override = os.environ.get(STATE_ENV_VAR, "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".gemini" / "config" / "haqi-state.json"


def load_state(path: Path | None = None) -> dict[str, Any]:
    state_path = path or get_state_path()
    default = {
        "persistent": False,
        "mode": "normal",
        "updatedAt": None,
        "statePath": str(state_path),
    }
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return default
        persistent = bool(raw.get("persistent", False))
        return {
            "persistent": persistent,
            "mode": "spinosaurus" if persistent else "normal",
            "updatedAt": raw.get("updatedAt"),
            "statePath": str(state_path),
        }
    except (OSError, ValueError):
        return default


def save_state(persistent: bool, path: Path | None = None) -> dict[str, Any]:
    state_path = path or get_state_path()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "persistent": bool(persistent),
        "mode": "spinosaurus" if persistent else "normal",
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    fd, tmp_name = tempfile.mkstemp(
        prefix=".haqi-state-", suffix=".tmp", dir=str(state_path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_name, state_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

    return {**payload, "statePath": str(state_path)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Toggle or inspect persistent Spinosaurus mode for haqi."
    )
    parser.add_argument("action", choices=["on", "off", "status"])
    args = parser.parse_args(argv)

    if args.action == "on":
        result = save_state(True)
    elif args.action == "off":
        result = save_state(False)
    else:
        result = load_state()

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
