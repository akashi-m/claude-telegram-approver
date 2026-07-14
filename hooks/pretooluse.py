#!/usr/bin/env python3
import os
import sys
import json

try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from ta.hookcommon import run_pretooluse, read_input
    out = run_pretooluse(read_input())
except Exception:
    # fail SAFE: force the normal permission prompt; never fail open
    out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask"}}

if out is not None:
    sys.stdout.write(json.dumps(out))
