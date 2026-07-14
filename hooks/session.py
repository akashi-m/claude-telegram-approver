#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import read_input, run_session

try:
    data = read_input()
    event = "start" if data.get("hook_event_name") == "SessionStart" else "end"
    run_session(data, event)
except Exception:
    pass  # fire-and-forget: never crash the hook
