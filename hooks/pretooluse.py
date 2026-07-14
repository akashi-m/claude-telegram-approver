#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, read_input, run_pretooluse

out = run_pretooluse(read_input())
if out is not None:
    emit(out)
