# Baseline and Feature Verification

## Repository identity

- Inspected base SHA: `c78b843a3fb8a37143dc3ef36bf78683b3b6e32e`
- Final base/main SHA at verification start: `c78b843a3fb8a37143dc3ef36bf78683b3b6e32e`
- Target repository: `https://github.com/donnie-alvin/Wash-wiki`
- Feature branch: `feat/washwiki-language-id`
- Baseline repair commit: `6fedbce`
- Feature implementation commit before final evidence: `7f584a0`

## Baseline reproduction

Python 3.12.12, fresh `.venv`, `AI_ENABLED=false`, temporary analytics log.

Commands:

```bash
AI_ENABLED=false ANALYTICS_LOG=/tmp/washwiki-events.jsonl .venv/bin/python -m pytest -q --tb=short
```

Result: baseline `50 passed, 7 failed`.

```bash
npx --yes node@24.24.0 --test
```

Result: baseline/feature local check `2 passed`.

## Baseline repair

Final command:

```bash
AI_ENABLED=false ANALYTICS_LOG=/tmp/washwiki-events.jsonl .venv/bin/python -m pytest -q --tb=short
```

Result: `59 passed`.

Node:

```bash
npx --yes node@24.24.0 --test
```

Result: `2 passed`.

WSGI smoke: `/` 200, `/health` 200, `/favicon.ico` 200, `/message` greeting 200 Shona, `/message` English switch 200 English, river question resolved `water_river_safe`, emergency escalation true.

## Historical log exposure

Tracked `events.jsonl` files were untracked with targeted ignore rules. Their contents were not inspected or published. The repository owner must review whether any historical content was exposed and rotate or sanitize if needed.
