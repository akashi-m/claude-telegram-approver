---
name: telegram-approver
description: Remote-control Claude Code from Telegram — approve/deny actions, answer choice questions, and send follow-up instructions when away from the keyboard. Use when the user says they are leaving or returning to the computer, asks to enable/disable remote approval, wants to toggle the Telegram approver (on/off/auto), check its status, adjust how much detail/privacy is sent to Telegram, run first-time setup, or stop the daemon.
---

# Telegram Approver

Удалённый пульт для Claude Code через Telegram. Аппрув действий кнопками,
ответы на выбор, пуши статуса, продолжение задач из чата. По умолчанию ВЫКЛЮЧЕН.

Это Claude Code ПЛАГИН: хуки (PreToolUse/Notification/Stop/SessionStart/
SessionEnd) ставятся и снимаются автоматически при `/plugin enable|disable
telegram-approver@akashi-m` — руками в `settings.json` ничего прописывать
не нужно и не стоит.

Неинтерактивные команды запускать через слэш-команду `/telegram-approver:pult`
(предпочтительно) либо напрямую: `python3 "${CLAUDE_PLUGIN_ROOT}/manage.py" ...`
(нужен python3.11+).

## Первая настройка (важно — руками пользователя)

Настройка вводит секретный токен бота, поэтому её выполняет САМ ПОЛЬЗОВАТЕЛЬ
в своём терминале:

```
python3 "${CLAUDE_PLUGIN_ROOT}/manage.py" setup
```

- **Claude НЕ должен запускать `setup` сам** — команда интерактивная (упадёт на
  EOF в неинтерактивном shell) и запрашивает токен.
- **Claude НИКОГДА не должен видеть, вводить, вставлять или пересказывать токен
  бота.** Токен пользователь вводит напрямую в приглашении (ввод скрыт, не
  попадает в историю/скроллбэк).
- Роль Claude — только назвать шаги и, при необходимости, запускать
  неинтерактивные команды (`mode`, `status`, `self-test`).

Шаги для пользователя: включить плагин (`/plugin enable telegram-approver@akashi-m`)
→ создать бота у @BotFather (`/newbot`) → запустить `setup` → ввести токен в
приглашении → написать своему боту `/start` → нажать Enter. `setup` сам
определит `chat_id` и отправит тестовое сообщение; хуки уже активны — их
устанавливает сам плагин, отдельно прописывать не требуется.

## Когда что делать

- **Пользователь уходит от компа / просит «включи пульт»:**
  `/telegram-approver:pult mode on` (или `mode auto` — эскалация только когда
  он реально отошёл).
- **Пользователь вернулся / «выключи»:** `/telegram-approver:pult mode off`.
- **Статус:** `/telegram-approver:pult status`.
- **Проверить связь:** `/telegram-approver:pult self-test`.
- **Остановить демон:** `python3 "${CLAUDE_PLUGIN_ROOT}/manage.py" stop`.
- **Приватность (что уходит в TG):**
  `/telegram-approver:pult detail abstract|medium|full`.
- **Полностью выключить (без удаления):** `/plugin disable telegram-approver@akashi-m`.

## Режимы

- `off` — всё как обычно в терминале, Telegram молчит (дефолт).
- `on` — все значимые действия уходят на аппрув в Telegram.
- `auto` — за компом (был активен < 2 мин) → терминал; отошёл → Telegram.

## Заметки

- Токен лежит в `~/.claude/telegram-approver/config.json` (chmod 600), не в git.
- По тайм-ауту ответа ничего не решается автоматически — откат на терминал.
- Демон стартует сам при первом хуке и гаснет после простоя.
- `manage.py install-hooks`/`uninstall` остаются в CLI только для ручной,
  не-плагинной установки (например, прямой checkout без `/plugin`). В обычном
  плагинном режиме их вызывать не нужно — хуки включает и выключает `/plugin
  enable|disable`.
