#!/usr/bin/env python3
import json
import os
import sys
import time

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


def acquire_singleton() -> bool:
    paths.ensure_dirs()
    p = paths.pid_path()
    if p.exists():
        try:
            old = int(p.read_text().strip())
            os.kill(old, 0)
            return False  # a live process holds it
        except (ValueError, ProcessLookupError, PermissionError, OSError):
            pass  # stale → take over
    try:
        fd = os.open(str(p), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except OSError:
        return False


def release_singleton() -> None:
    try:
        paths.pid_path().unlink(missing_ok=True)
    except OSError:
        pass


def _handle_callback(data: str) -> None:
    parts = data.split(":")
    if len(parts) >= 2 and parts[0] in ("approve", "deny"):
        ipc.write_response(parts[1], {"decision": parts[0]})
    elif len(parts) >= 3 and parts[0] == "pick":
        try:
            ipc.write_response(parts[1], {"decision": "pick", "index": int(parts[2])})
        except ValueError:
            pass


def _handle_command(text, client, cfg) -> None:
    cmd = text.split()[0].lower() if text.split() else ""
    owner = cfg.get("owner_chat_id")
    if cmd == "/status":
        client.send_message(owner, "🤖 Telegram Approver активен.")
    elif cmd == "/stop":
        client.send_message(owner, "🛑 Останавливаю демон.")
        release_singleton()
        os._exit(0)
    elif cmd in ("/help", "/start"):
        client.send_message(owner,
            "Кнопки — аппрув действий. Текстом — новая инструкция для Claude.")


def route_update(norm, client, cfg) -> None:
    if norm.get("chat_id") != int(cfg.get("owner_chat_id") or 0):
        log(f"ignored non-owner chat {norm.get('chat_id')}")
        return
    if norm["kind"] == "callback":
        client.answer_callback_query(norm.get("callback_id"), "принято")
        _handle_callback(norm.get("data", ""))
    elif norm["kind"] == "message":
        ipc.push_inbox(norm.get("text", ""))
    elif norm["kind"] == "command":
        _handle_command(norm.get("text", ""), client, cfg)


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


def _sessions_active() -> bool:
    p = paths.state_path()
    if not p.exists():
        return False
    try:
        return bool(json.loads(p.read_text()).get("sessions"))
    except (json.JSONDecodeError, OSError):
        return False


def one_iteration(state, client, cfg) -> None:
    try:
        updates = client.get_updates(state["offset"], timeout=2)
    except Exception as e:
        log(f"get_updates error: {e}")
        updates = []
    for up in updates:
        norm = parse_update(up)
        if norm.get("update_id") is not None:
            state["offset"] = norm["update_id"] + 1
        route_update(norm, client, cfg)
    for rec in ipc.claim_requests():
        try:
            process_request(rec, client, cfg)
            state["last_activity"] = time.time()
        except Exception as e:
            log(f"process_request error: {e}")


def main() -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("config not ready", file=sys.stderr)
        return 1
    if not acquire_singleton():
        print("daemon already running", file=sys.stderr)
        return 0
    client = TelegramClient(cfg["bot_token"])
    state = {"offset": 0, "last_activity": time.time()}
    idle_shutdown = cfg.get("daemon_idle_shutdown_seconds", 900)
    log("daemon started")
    try:
        while True:
            one_iteration(state, client, cfg)
            pending = any(paths.requests_dir().glob("*.json"))
            if not _sessions_active() and not pending:
                if time.time() - state["last_activity"] > idle_shutdown:
                    log("idle shutdown")
                    break
            time.sleep(0.5)
    finally:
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
