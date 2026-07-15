---
description: Toggle the Telegram approver remote pult (mode on|off|auto) or check status
---
Run exactly this in bash and report the result to the user:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/manage.py" $ARGUMENTS
```

`$ARGUMENTS` is one of: `mode on`, `mode off`, `mode auto`, `status`, `self-test`, `detail abstract|medium|full`.
