import json
import os

from ta import paths

DEFAULTS = {
    "bot_token": "",
    "owner_chat_id": 0,
    "detail_level": "abstract",
    "approval": {"timeout_seconds": 1800, "on_timeout": "ask"},
    "auto_mode": {"idle_threshold_seconds": 120},
    "continuation": {"enabled": True, "wait_seconds": 60},
    "notifications": {
        "on_stop": True,
        "on_error": True,
        "on_idle": True,
        "on_session_start": False,
    },
    "daemon_idle_shutdown_seconds": 900,
}


def _deep_merge(base: dict, over: dict) -> dict:
    out = json.loads(json.dumps(base))  # deep copy so nested defaults are never shared
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    p = paths.config_path()
    if not p.exists():
        return json.loads(json.dumps(DEFAULTS))
    try:
        user = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return json.loads(json.dumps(DEFAULTS))
    if not isinstance(user, dict):
        return json.loads(json.dumps(DEFAULTS))
    return _deep_merge(DEFAULTS, user)


def save_config(cfg: dict) -> None:
    paths.ensure_dirs()
    p = paths.config_path()
    tmp = p.parent / (p.name + ".tmp")
    data = json.dumps(cfg, indent=2, ensure_ascii=False)
    # Create the tmp file pre-restricted (0600) so the token is never briefly
    # world-readable between write and chmod (TOCTOU).
    fd = os.open(str(tmp), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    os.write(fd, data.encode())
    os.close(fd)
    os.replace(tmp, p)


def is_ready(cfg: dict) -> bool:
    return bool(cfg.get("bot_token")) and int(cfg.get("owner_chat_id") or 0) != 0
