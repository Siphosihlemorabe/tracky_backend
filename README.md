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
python scripts/seed.py           # optional; does nothing if items exist
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/ — that is the Today view.

## Tests

```bash
pytest
```

Tests never touch the network, but they do need the database container running:
each run creates `tracky_test`, migrates it with `alembic upgrade head`, and
truncates between tests.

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
scripts/           local helpers (seed)
tests/
```

`NOTES.md` records decisions taken where the spec left room.
