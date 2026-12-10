#!/usr/bin/env python3
"""Stub of `claude -p --output-format json` for offline tests (no network, no cost).

Env: FAKE_CLAUDE_MODE = ok | invalid | fail | ratelimit_once | usage_limit;
FAKE_CLAUDE_COST (USD, default 0.05); FAKE_CLAUDE_SLEEP (seconds before answering);
FAKE_CLAUDE_STATE (dir for call logs).
The label is `primary` if the prompt contains STUB_PRIMARY, `not_relevant` if it contains
STUB_NOT_RELEVANT, else `secondary`.
"""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

if "--version" in sys.argv:
    print("0.0.0 (fake claude)")
    sys.exit(0)

prompt = sys.stdin.read()
digest = hashlib.sha256(prompt.encode()).hexdigest()[:16]
state = Path(os.environ.get("FAKE_CLAUDE_STATE", "/tmp/fake-claude-state"))
state.mkdir(parents=True, exist_ok=True)
with open(state / "calls.log", "a") as log:
    log.write(digest + "\n")

time.sleep(float(os.environ.get("FAKE_CLAUDE_SLEEP", "0")))
mode = os.environ.get("FAKE_CLAUDE_MODE", "ok")
if mode == "fail":
    print("Error: stub failure", file=sys.stderr)
    sys.exit(1)
if mode == "usage_limit":
    print(
        json.dumps(
            {
                "type": "result",
                "is_error": True,
                "api_error_status": 429,
                "api_error": "usage_limit_reached",
                "total_cost_usd": 0,
                "result": "You've hit your 5-hour limit",
            }
        )
    )
    sys.exit(1)
if mode == "ratelimit_once" and not (state / f"{digest}.seen").exists():
    (state / f"{digest}.seen").touch()
    print("API Error: 429 rate limit exceeded", file=sys.stderr)
    sys.exit(1)

if "STUB_PRIMARY" in prompt:
    label = "primary"
elif "STUB_NOT_RELEVANT" in prompt:
    label = "not_relevant"
else:
    label = "secondary"
if mode == "invalid":
    label = "maybe"
cost = float(os.environ.get("FAKE_CLAUDE_COST", "0.05"))
print(
    json.dumps(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": json.dumps({"decision": label, "comment": "stub"}),
            "total_cost_usd": cost,
            "duration_ms": 10,
            "usage": {
                "input_tokens": 3,
                "output_tokens": 20,
                "cache_creation_input_tokens": len(prompt) // 4,
                "cache_read_input_tokens": 100,
            },
        }
    )
)
