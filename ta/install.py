import json
import os
import sys
from pathlib import Path

# (event, matcher_or_None, script, timeout_or_None)
# PreToolUse timeout must exceed approval.timeout_seconds (default 1800) → 1900.
# Stop timeout must exceed continuation.wait_seconds (default 60) → 120.
HOOK_SPECS = [
    ("PreToolUse", "Bash|Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion", "pretooluse.py", 1900),
    ("Notification", None, "notification.py", None),
    ("Stop", None, "stop.py", 120),
    ("SessionStart", None, "session.py", None),
    ("SessionEnd", None, "session.py", None),
]


class SettingsUnreadable(Exception):
    pass


def _our_command(repo_dir: str, script: str) -> str:
    return f"{sys.executable} {os.path.join(repo_dir, 'hooks', script)}"


def _strip_ours(entry: dict, repo_dir: str) -> list:
    marker = os.path.join(repo_dir, "hooks")
    return [h for h in entry.get("hooks", []) if marker not in h.get("command", "")]


def merge_hooks_into_settings(settings: dict, repo_dir: str) -> dict:
    settings = json.loads(json.dumps(settings))
    hooks = settings.setdefault("hooks", {})
    for event, matcher, script, timeout in HOOK_SPECS:
        entries = []
        for entry in hooks.get(event, []):
            kept = _strip_ours(entry, repo_dir)
            if kept:
                new_entry = dict(entry)
                new_entry["hooks"] = kept
                entries.append(new_entry)
        cmd = {"type": "command", "command": _our_command(repo_dir, script)}
        if timeout:
            cmd["timeout"] = timeout
        block = {"hooks": [cmd]}
        if matcher:
            block["matcher"] = matcher
        entries.append(block)
        hooks[event] = entries
    return settings


def unmerge_hooks_from_settings(settings: dict, repo_dir: str) -> dict:
    settings = json.loads(json.dumps(settings))
    hooks = settings.get("hooks", {})
    for event in list(hooks.keys()):
        entries = []
        for entry in hooks[event]:
            kept = _strip_ours(entry, repo_dir)
            if kept:
                new_entry = dict(entry)
                new_entry["hooks"] = kept
                entries.append(new_entry)
        if entries:
            hooks[event] = entries
        else:
            del hooks[event]
    if "hooks" in settings and not settings["hooks"]:
        del settings["hooks"]
    return settings


def settings_path() -> Path:
    return Path.home() / ".claude" / "settings.json"


def read_settings() -> dict:
    p = settings_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError) as e:
        raise SettingsUnreadable(f"{p} exists but can't be read/parsed: {e}")
    if not isinstance(data, dict):
        raise SettingsUnreadable(f"{p} is not a JSON object")
    return data


def write_settings_with_backup(settings: dict) -> None:
    p = settings_path()
    if p.exists():
        backup = p.parent / "settings.json.ta-backup"
        backup.write_text(p.read_text())
    tmp = p.parent / "settings.json.tmp"
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False))
    os.replace(tmp, p)
