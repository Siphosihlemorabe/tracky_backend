# tracky_backend

Answers two questions: **what should I work on today**, and **is what I'm learning
actually accumulating**. See [CLAUDE.md](CLAUDE.md) for scope, domain rules and the
slice plan.

## Running it locally

```bash
docker compose up -d db          # Postgres 16 on :5434
python -m venv .venv
.venv/Scripts/activate           # Windows; source .venv/bin/activate elsewhere
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

## Tests

```bash
pytest
```

Tests never touch the network.

## Layout

```
app/
  main.py          app factory and router wiring
  core/            config, db session, shared deps, domain constants, templating
  features/        one self-contained package per feature
  templates/       shared layout
  static/          hand-written css, vendored htmx
alembic/           hand-written migrations
specs/             one spec per feature, written before the code
tests/
```
