import os
from pathlib import Path


def runtime_dir() -> Path:
    override = os.environ.get("TA_RUNTIME_DIR")
    if override:
        return Path(override)
    return Path.home() / ".claude" / "telegram-approver"


def config_path() -> Path:
    return runtime_dir() / "config.json"


def mode_path() -> Path:
    return runtime_dir() / "mode"


def pid_path() -> Path:
    return runtime_dir() / "daemon.pid"


def state_path() -> Path:
    return runtime_dir() / "state.json"


def log_path() -> Path:
    return runtime_dir() / "daemon.log"


def requests_dir() -> Path:
    return runtime_dir() / "requests"


def responses_dir() -> Path:
    return runtime_dir() / "responses"


def inbox_dir() -> Path:
    return runtime_dir() / "inbox"


def ensure_dirs() -> None:
    for d in (runtime_dir(), requests_dir(), responses_dir(), inbox_dir()):
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(d, 0o700)  # enforce on pre-existing dirs too
        except OSError:
            pass
