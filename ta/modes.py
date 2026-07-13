from ta import paths

VALID = {"off", "on", "auto"}


def get_mode() -> str:
    p = paths.mode_path()
    if not p.exists():
        return "off"
    try:
        m = p.read_text().strip()
    except OSError:
        return "off"
    return m if m in VALID else "off"


def set_mode(mode: str) -> None:
    if mode not in VALID:
        raise ValueError(f"invalid mode: {mode!r} (expected one of {sorted(VALID)})")
    paths.ensure_dirs()
    p = paths.mode_path()
    tmp = p.parent / (p.name + ".tmp")
    tmp.write_text(mode)
    tmp.replace(p)
