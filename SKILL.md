---
name: telegram-approver
description: Remote-control Claude Code from Telegram — approve/deny actions, answer choice questions, and send follow-up instructions when away from the keyboard. Use when the user says they are leaving or returning to the computer, asks to enable/disable remote approval, wants to toggle the Telegram approver (on/off/auto), check its status, run first-time setup, or stop the daemon.
---

# Telegram Approver

Удалённый пульт для Claude Code через Telegram. Аппрув действий кнопками,
ответы на выбор, пуши статуса, продолжение задач из чата. По умолчанию ВЫКЛЮЧЕН.

**Дом:** `~/.claude/skills/telegram-approver` (обозначается ниже как REPO).
Все команды запускать через `python3` (нужен 3.11+).

## Когда что делать

- **Первая настройка** (нет бота/токена): выполни
  `python3 REPO/manage.py setup` и проведи пользователя по шагам (создать бота
  у @BotFather, написать боту, получить chat_id, тест, установка хуков).
- **Пользователь уходит от компа / просит «включи пульт»:**
  `python3 REPO/manage.py mode on`  (или `auto` — эскалация только когда он реально отошёл).
- **Пользователь вернулся / «выключи»:** `python3 REPO/manage.py mode off`.
- **Статус:** `python3 REPO/manage.py status`.
- **Проверить связь:** `python3 REPO/manage.py self-test`.
- **Остановить демон:** `python3 REPO/manage.py stop`.
- **Приватность (что уходит в TG):** `python3 REPO/manage.py detail abstract|medium|full`.
- **Полностью удалить хуки:** `python3 REPO/manage.py uninstall`.

Замени `REPO` на `/Users/iman/.claude/skills/telegram-approver`.

## Режимы

- `off` — всё как обычно в терминале, Telegram молчит (дефолт).
- `on` — все значимые действия уходят на аппрув в Telegram.
- `auto` — за компом (был активен < 2 мин) → терминал; отошёл → Telegram.

## Заметки

- Токен лежит в `~/.claude/telegram-approver/config.json` (chmod 600), не в git.
- По тайм-ауту ответа ничего не решается автоматически — откат на терминал.
- Демон стартует сам при первом хуке и гаснет после простоя.
