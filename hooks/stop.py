#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, read_input, run_stop

try:
    out = run_stop(read_input())
except Exception:
    out = None  # on error emit nothing → don't block Claude
if out is not None:
    emit(out)
