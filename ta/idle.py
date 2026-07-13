import subprocess


def parse_hid_idle(ioreg_output: str) -> float:
    """Parse HIDIdleTime (nanoseconds) → seconds. -1.0 if absent."""
    for line in ioreg_output.splitlines():
        if "HIDIdleTime" in line:
            parts = line.split("=")
            if len(parts) == 2:
                try:
                    return int(parts[1].strip()) / 1_000_000_000.0
                except ValueError:
                    continue
    return -1.0


def idle_seconds() -> float:
    """Seconds since last keyboard/mouse input (macOS). 0.0 if undetectable
    (fail-safe: treat as active → route to terminal, not Telegram)."""
    try:
        out = subprocess.run(["ioreg", "-c", "IOHIDSystem"],
                             capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return 0.0
    val = parse_hid_idle(out)
    return val if val >= 0 else 0.0
