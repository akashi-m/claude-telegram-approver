# Telegram Approver

Claude Code плагин: удалённый пульт для сессии через Telegram. Аппрув/деny
действий (`Bash`, `Write`, `Edit`, `MultiEdit`, `NotebookEdit`,
`AskUserQuestion`) кнопками прямо в чате, ответы на вопросы Claude, пуши
статуса/уведомлений и возможность отправить боту продолжение задачи, когда
ты не за компьютером. По умолчанию режим `off` — в терминале всё как обычно,
Telegram молчит.

Реализация — stdlib-only Python 3.11+ (`ta/` пакет, `daemon.py`, тонкие
хук-шимы в `hooks/`), без внешних зависимостей. 71 тест (`tests/`).

## Установка

```
/plugin marketplace add akashi-m/<REPO>
/plugin install telegram-approver@akashi-m
/plugin enable telegram-approver@akashi-m
```

`enable` сразу активирует хуки (`PreToolUse`, `Notification`, `Stop`,
`SessionStart`, `SessionEnd`) — руками в `settings.json` ничего прописывать
не нужно и не стоит.

## Первая настройка

Настройка вводит секретный токен бота, поэтому запускать её должен САМ
ПОЛЬЗОВАТЕЛЬ в своём терминале — не Claude: команда интерактивная (падает на
EOF без TTY) и запрашивает токен через скрытый ввод (`getpass`), который
никогда не должен проходить через модель.

1. Создать бота у [@BotFather](https://t.me/BotFather) → `/newbot` → скопировать токен.
2. В сессии Claude Code (с включённым плагином) попроси Claude помочь с
   первоначальной настройкой telegram-approver. Claude не станет запускать
   `setup` сам, но назовёт точную команду с уже разрешённым путём плагина
   (`${CLAUDE_PLUGIN_ROOT}` резолвится в реальный путь установки — он
   версионирован и меняется при обновлении плагина, поэтому не фиксирован
   заранее). Скопируй эту команду и выполни в своём терминале:
   ```
   python3 "<путь-к-плагину>/manage.py" setup
   ```
   (при локальной разработке из git-клона путь — это просто корень репозитория).
3. Вставь токен в приглашение (ввод скрыт, не попадает в историю).
4. Напиши своему боту любое сообщение (например `/start`), нажми Enter.

`setup` сам определит `chat_id`, сохранит конфиг в
`~/.claude/telegram-approver/config.json` (chmod 600, не в git) и отправит
тестовое сообщение. Хуки уже активны — их установил плагин при `enable`.

## Как переключать

Слэш-команда внутри Claude Code:

```
/telegram-approver:pult mode on      # улетаю от компа — всё на аппрув в Telegram
/telegram-approver:pult mode auto    # эскалация в Telegram, только если реально отошёл
/telegram-approver:pult mode off     # вернулся — тихо, всё в терминале (дефолт)
/telegram-approver:pult status
/telegram-approver:pult self-test
/telegram-approver:pult detail abstract|medium|full   # приватность: что уходит в TG
```

Полностью выключить (без удаления плагина): `/plugin disable telegram-approver@akashi-m`.

## Режимы

- `off` — всё как обычно в терминале, Telegram молчит (дефолт).
- `on` — все значимые действия уходят на аппрув в Telegram.
- `auto` — за компом (был активен < 2 мин) → терминал; отошёл → Telegram.
- Тайм-аут ответа ничего не решает автоматически — откат на терминал.
- Демон стартует сам при первом хуке и гаснет после простоя.

## Troubleshooting

### macOS: `SSLCertVerificationError: self-signed certificate in certificate chain`

**Симптом**: `setup`/`self-test` падает с TLS-ошибкой при обращении к Telegram
Bot API.

**Причина**: сборка Python с python.org для macOS ставится без системных
корневых сертификатов CA — стандартный модуль `ssl` не может проверить
цепочку сертификатов `api.telegram.org`.

**Решение**: выполнить постустановочный скрипт, который кладёт сертификаты
`certifi` в связку доверия этого интерпретатора:

```
"/Applications/Python 3.11/Install Certificates.command"
```

Путь зависит от установленной минорной версии — посмотри, что реально есть в
`/Applications/Python 3.*/`. После запуска `self-test`/`setup` должны пройти.

### Плагин установлен, но хуки не срабатывают

Проверь, что плагин включён: `/plugin list` (или `claude plugin list`) должен
показывать `telegram-approver@akashi-m` как enabled. Если плагин был
включён/обновлён в текущей сессии, выполни `/reload-plugins`.

## Разработка / тесты

```
PYTHONPATH=. python3 -m unittest discover -s tests -t .
```
