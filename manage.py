#!/usr/bin/env python3
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ta import config as cfgmod
from ta import install, modes, paths
from ta.telegram import TelegramClient


def cmd_mode(args) -> int:
    if not args:
        print(modes.get_mode()); return 0
    try:
        modes.set_mode(args[0])
    except ValueError as e:
        print(str(e), file=sys.stderr); return 2
    print(f"mode = {args[0]}")
    return 0


def cmd_detail(args) -> int:
    if not args or args[0] not in ("abstract", "medium", "full"):
        print("usage: detail abstract|medium|full", file=sys.stderr); return 2
    cfg = cfgmod.load_config()
    cfg["detail_level"] = args[0]
    cfgmod.save_config(cfg)
    print(f"detail_level = {args[0]}")
    return 0


def cmd_status(_args) -> int:
    cfg = cfgmod.load_config()
    print(f"mode         : {modes.get_mode()}")
    print(f"detail_level : {cfg['detail_level']}")
    print(f"configured   : {cfgmod.is_ready(cfg)}")
    p = paths.pid_path()
    alive = False
    if p.exists():
        try:
            os.kill(int(p.read_text().strip()), 0); alive = True
        except (ValueError, OSError):
            alive = False
    print(f"daemon       : {'running' if alive else 'stopped'}")
    return 0


def cmd_stop(_args) -> int:
    p = paths.pid_path()
    if not p.exists():
        print("daemon not running"); return 0
    try:
        os.kill(int(p.read_text().strip()), 15)
        print("sent stop signal")
    except (ValueError, OSError):
        print("daemon not running")
    return 0


def cmd_selftest(_args) -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("not configured — run: manage.py setup", file=sys.stderr); return 1
    try:
        mid = TelegramClient(cfg["bot_token"]).send_message(
            cfg["owner_chat_id"], "✅ self-test: связь работает")
    except Exception as e:
        print(f"self-test failed: {e}", file=sys.stderr); return 1
    if mid is None:
        print("self-test failed: Telegram did not accept the message (check token/chat)",
              file=sys.stderr); return 1
    print(f"sent message_id={mid}"); return 0


def cmd_install_hooks(_args) -> int:
    repo = os.path.dirname(os.path.abspath(__file__))
    try:
        current = install.read_settings()
    except install.SettingsUnreadable as e:
        print(f"НЕ трогаю settings.json — почини его вручную: {e}", file=sys.stderr)
        return 1
    s = install.merge_hooks_into_settings(current, repo)
    install.write_settings_with_backup(s)
    print(f"hooks installed into {install.settings_path()} (backup: settings.json.ta-backup)")
    return 0


def cmd_uninstall(_args) -> int:
    repo = os.path.dirname(os.path.abspath(__file__))
    try:
        current = install.read_settings()
    except install.SettingsUnreadable as e:
        print(f"НЕ трогаю settings.json — почини его вручную: {e}", file=sys.stderr)
        return 1
    s = install.unmerge_hooks_from_settings(current, repo)
    install.write_settings_with_backup(s)
    modes.set_mode("off")
    print("hooks removed; mode set to off")
    return 0


def cmd_setup(_args) -> int:
    """Interactive install run by the USER in their own terminal.

    The user types the bot token directly at the getpass prompt (never echoed).
    Claude must NOT run this command: it is interactive (crashes on EOF) and
    Claude must never see, type, paste, or relay the bot token.
    """
    print("=== Telegram Approver setup ===")
    print("1) Открой @BotFather в Telegram → /newbot → скопируй токен.")
    token = getpass.getpass("Вставь токен бота: ").strip()
    print("2) Напиши своему боту любое сообщение (например /start), затем нажми Enter.")
    input("   Нажми Enter когда написал боту... ")
    client = TelegramClient(token)
    updates = client.get_updates(0, timeout=2)
    chat_id = None
    for up in reversed(updates):
        msg = up.get("message") or up.get("callback_query", {}).get("message")
        if msg:
            chat_id = msg.get("chat", {}).get("id")
            break
    if not chat_id:
        print("Не удалось определить chat_id. Напиши боту и запусти setup снова.",
              file=sys.stderr)
        return 1
    cfg = cfgmod.load_config()
    cfg["bot_token"] = token
    cfg["owner_chat_id"] = chat_id
    cfgmod.save_config(cfg)
    modes.set_mode("off")
    print(f"Определён chat_id = {chat_id}. Отправляю тестовое сообщение...")
    if cmd_selftest([]) != 0:
        return 1
    rc = cmd_install_hooks([])
    if rc != 0:
        print("Конфиг сохранён и self-test прошёл, но settings.json нечитаем — "
              "почини и запусти: manage.py install-hooks", file=sys.stderr)
        return rc
    print("Готово. Скажи Claude «включи пульт» когда будешь уходить.")
    return 0


COMMANDS = {
    "mode": cmd_mode, "detail": cmd_detail, "status": cmd_status,
    "stop": cmd_stop, "self-test": cmd_selftest, "install-hooks": cmd_install_hooks,
    "uninstall": cmd_uninstall, "setup": cmd_setup,
}


def main(argv) -> int:
    if not argv or argv[0] not in COMMANDS:
        print(f"usage: manage.py [{' | '.join(COMMANDS)}]", file=sys.stderr)
        return 2
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
