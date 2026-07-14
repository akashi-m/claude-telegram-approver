#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, pre_ask, read_input, run_pretooluse

try:
    out = run_pretooluse(read_input())
except Exception:
    # PreToolUse must NEVER fail open: an uncaught error → non-zero exit with
    # empty stdout → Claude Code would run the gated tool WITHOUT approval.
    out = pre_ask()
if out is not None:
    emit(out)
