#!/usr/bin/env python3
import json
import os
import re
import sys
import time
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ta import config as cfgmod
from ta import ipc, paths
from ta.telegram import TelegramClient, parse_update


def log(msg: str) -> None:
    try:
        with open(paths.log_path(), "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def _write_pid(p) -> bool:
    """Exclusively create the pid file and write our pid. False if it exists."""
    try:
        fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    except OSError:
        return False
    try:
        os.write(fd, str(os.getpid()).encode())
    finally:
        os.close(fd)
    return True


def acquire_singleton() -> bool:
    paths.ensure_dirs()
    p = paths.pid_path()
    if _write_pid(p):
        return True
    # A pid file already exists — decide whether its holder is alive.
    try:
        old = int(p.read_text().strip())
        os.kill(old, 0)
        return False  # a live process holds it
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        pass  # stale (or unreadable) → take over
    # Stale lock: remove it and retry the exclusive create exactly once.
    try:
        p.unlink(missing_ok=True)
    except OSError:
        return False
    return _write_pid(p)


def release_singleton() -> None:
    # Only remove the lock if it is still ours; a losing starter must never
    # delete the live winner's pid file.
    p = paths.pid_path()
    try:
        if int(p.read_text().strip()) == os.getpid():
            p.unlink(missing_ok=True)
    except (ValueError, OSError):
        pass


def _offset_path():
    return paths.runtime_dir() / "offset"


def _load_offset() -> int:
    try:
        return int(_offset_path().read_text().strip())
    except (ValueError, OSError):
        return 0


def _save_offset(n: int) -> None:
    p = _offset_path()
    tmp = p.parent / (p.name + ".tmp")
    try:
        tmp.write_text(str(n))
        os.replace(tmp, p)
    except OSError:
        pass


def _is_conflict(exc) -> bool:
    return isinstance(exc, urllib.error.HTTPError) and exc.code == 409


_RID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _handle_callback(data: str) -> None:
    parts = data.split(":")
    if len(parts) >= 2 and parts[0] in ("approve", "deny"):
        rid = parts[1]
        if not _RID_RE.match(rid):
            log(f"rejected callback with bad rid: {rid!r}")
            return
        ipc.write_response(rid, {"decision": parts[0]})
    elif len(parts) >= 3 and parts[0] == "pick":
        rid = parts[1]
        if not _RID_RE.match(rid):
            log(f"rejected callback with bad rid: {rid!r}")
            return
        try:
            ipc.write_response(rid, {"decision": "pick", "index": int(parts[2])})
        except ValueError:
            log(f"bad pick index in callback: {data!r}")
    else:
        log(f"unknown callback data: {data!r}")


def _handle_command(text, client, cfg):
    parts = text.split()
    cmd = parts[0].lower() if parts else ""
    owner = cfg.get("owner_chat_id")
    if cmd == "/status":
        client.send_message(owner, "🤖 Telegram Approver активен.")
    elif cmd == "/stop":
        client.send_message(owner, "🛑 Останавливаю демон.")
        return "stop"
    elif cmd in ("/help", "/start"):
        client.send_message(owner,
            "Кнопки — аппрув действий. Текстом — новая инструкция для Claude.")
    return None


def route_update(norm, client, cfg, state):
    if norm.get("chat_id") != int(cfg.get("owner_chat_id") or 0):
        log(f"ignored non-owner chat {norm.get('chat_id')}")
        return None
    state["last_activity"] = time.time()  # any owner activity keeps the daemon alive
    if norm["kind"] == "callback":
        client.answer_callback_query(norm.get("callback_id"), "принято")
        _handle_callback(norm.get("data", ""))
    elif norm["kind"] == "message":
        ipc.push_inbox(norm.get("text", ""))
    elif norm["kind"] == "command":
        return _handle_command(norm.get("text", ""), client, cfg)
    return None


def process_request(rec, client, cfg) -> None:
    rid, rtype, payload = rec["id"], rec["type"], rec.get("payload", {})
    owner = cfg.get("owner_chat_id")
    if rtype == "notify":
        client.send_message(owner, payload.get("text", "(пусто)"))
    elif rtype == "approval":
        buttons = [[("✅ Разрешить", f"approve:{rid}"), ("❌ Запретить", f"deny:{rid}")]]
        client.send_message(owner, payload.get("text", "Запрос"), buttons=buttons)
    elif rtype == "question":
        opts = payload.get("options", [])
        buttons = [[(o, f"pick:{rid}:{i}")] for i, o in enumerate(opts)]
        client.send_message(owner, payload.get("text", "Вопрос"), buttons=buttons)
    else:
        log(f"unknown request type: {rtype!r} (id={rid})")


def _sessions_active() -> bool:
    p = paths.state_path()
    if not p.exists():
        return False
    try:
        return bool(json.loads(p.read_text()).get("sessions"))
    except (json.JSONDecodeError, OSError):
        return False


def one_iteration(state, client, cfg) -> bool:
    """Run one poll/dispatch cycle. Returns True if the daemon should stop."""
    stop = False
    try:
        updates = client.get_updates(state["offset"], timeout=2)
    except Exception as e:
        if _is_conflict(e):
            log("getUpdates 409 conflict — exiting")
            return True
        log(f"get_updates error: {e}")
        updates = []
    for up in updates:
        norm = parse_update(up)
        if norm.get("update_id") is not None:
            state["offset"] = norm["update_id"] + 1
        try:
            if route_update(norm, client, cfg, state) == "stop":
                stop = True
        except Exception as e:
            log(f"route_update error: {e}")
    if updates:
        _save_offset(state["offset"])
    for rec in ipc.claim_requests():
        try:
            process_request(rec, client, cfg)
            state["last_activity"] = time.time()
        except Exception as e:
            log(f"process_request error: {e}")
    return stop


def main() -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("config not ready", file=sys.stderr)
        return 1
    if not acquire_singleton():
        print("daemon already running", file=sys.stderr)
        return 0
    client = TelegramClient(cfg["bot_token"])
    state = {"offset": _load_offset(), "last_activity": time.time()}
    # Floor the shutdown window so it always outlives a pending approval.
    idle_shutdown = max(cfg.get("daemon_idle_shutdown_seconds", 900),
                        cfg["approval"]["timeout_seconds"] + 120)
    log("daemon started")
    try:
        while True:
            if one_iteration(state, client, cfg):
                log("stop requested")
                break
            pending = any(paths.requests_dir().glob("*.json"))
            if not _sessions_active() and not pending:
                if time.time() - state["last_activity"] > idle_shutdown:
                    log("idle shutdown")
                    break
            time.sleep(0.5)
    finally:
        _save_offset(state["offset"])
        release_singleton()
        log("daemon stopped")
    return 0


def self_test() -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("config not ready (run setup first)", file=sys.stderr)
        return 1
    mid = TelegramClient(cfg["bot_token"]).send_message(
        cfg["owner_chat_id"], "✅ self-test: связь с ботом работает")
    print(f"sent message_id={mid}")
    return 0


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else main())
