#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, read_input, run_notification

try:
    out = run_notification(read_input())
except Exception:
    out = None  # fire-and-forget: never crash the hook
if out is not None:
    emit(out)
