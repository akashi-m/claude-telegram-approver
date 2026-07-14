---
name: telegram-approver
description: Remote-control Claude Code from Telegram — approve/deny actions, answer choice questions, and send follow-up instructions when away from the keyboard. Use when the user says they are leaving or returning to the computer, asks to enable/disable remote approval, wants to toggle the Telegram approver (on/off/auto), check its status, adjust how much detail/privacy is sent to Telegram, run first-time setup, or stop the daemon.
---

# Telegram Approver

Удалённый пульт для Claude Code через Telegram. Аппрув действий кнопками,
ответы на выбор, пуши статуса, продолжение задач из чата. По умолчанию ВЫКЛЮЧЕН.

Все команды запускать через `python3` (нужен 3.11+). Пути пиши через `~` —
bash сам разворачивает: `~/.claude/skills/telegram-approver`.

## Первая настройка (важно — руками пользователя)

Настройка вводит секретный токен бота, поэтому её выполняет САМ ПОЛЬЗОВАТЕЛЬ
в своём терминале:

```
python3 ~/.claude/skills/telegram-approver/manage.py setup
```

- **Claude НЕ должен запускать `setup` сам** — команда интерактивная (упадёт на
  EOF в неинтерактивном shell) и запрашивает токен.
- **Claude НИКОГДА не должен видеть, вводить, вставлять или пересказывать токен
  бота.** Токен пользователь вводит напрямую в приглашении (ввод скрыт, не
  попадает в историю/скроллбэк).
- Роль Claude — только назвать шаги и, при необходимости, запускать
  НЕинтерактивные команды (`mode`, `status`, `self-test`, `install-hooks`,
  `uninstall`).

Шаги для пользователя: создать бота у @BotFather (`/newbot`) → запустить `setup`
→ ввести токен в приглашении → написать своему боту `/start` → нажать Enter.
setup сам определит chat_id, отправит тестовое сообщение и пропишет хуки.

## Когда что делать

- **Пользователь уходит от компа / просит «включи пульт»:**
  `python3 ~/.claude/skills/telegram-approver/manage.py mode on`
  (или `auto` — эскалация только когда он реально отошёл).
- **Пользователь вернулся / «выключи»:**
  `python3 ~/.claude/skills/telegram-approver/manage.py mode off`.
- **Статус:** `python3 ~/.claude/skills/telegram-approver/manage.py status`.
- **Проверить связь:** `python3 ~/.claude/skills/telegram-approver/manage.py self-test`.
- **Остановить демон:** `python3 ~/.claude/skills/telegram-approver/manage.py stop`.
- **Приватность (что уходит в TG):**
  `python3 ~/.claude/skills/telegram-approver/manage.py detail abstract|medium|full`.
- **Переустановить хуки** (например после «settings.json нечитаем» в setup, когда
  пользователь починил файл):
  `python3 ~/.claude/skills/telegram-approver/manage.py install-hooks`.
- **Полностью удалить хуки:**
  `python3 ~/.claude/skills/telegram-approver/manage.py uninstall`.

## Режимы

- `off` — всё как обычно в терминале, Telegram молчит (дефолт).
- `on` — все значимые действия уходят на аппрув в Telegram.
- `auto` — за компом (был активен < 2 мин) → терминал; отошёл → Telegram.

## Заметки

- Токен лежит в `~/.claude/telegram-approver/config.json` (chmod 600), не в git.
- По тайм-ауту ответа ничего не решается автоматически — откат на терминал.
- Демон стартует сам при первом хуке и гаснет после простоя.
- `install-hooks`/`uninstall` не тронут `~/.claude/settings.json`, если он
  существует, но не парсится (сначала попросят починить вручную); при записи
  создаётся бэкап `settings.json.ta-backup`.
