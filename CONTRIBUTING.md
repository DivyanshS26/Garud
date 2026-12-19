# Contributing

This is a master's thesis project (one developer). This file describes how to set up the project, which checks must pass, and the few rules that protect the research results.

## Setup

Requirements: [uv](https://docs.astral.sh/uv/), Docker with Docker Compose, Git. uv installs the right Python version itself.

```bash
git clone <repository-url>
cd <repository>
uv sync                  # creates .venv and installs the locked dependencies
cp .env.example .env     # Windows PowerShell: Copy-Item .env.example .env
```

Edit `.env` and set `NEO4J_PASSWORD` (the other values are placeholders until the sprint that needs them). Keep the `COMPOSE_FILE=docker/docker-compose.yml` line: it lets `docker compose` find the compose file in `docker/` from the repository root.

`.env` holds secrets and is never committed. `.env.example` holds placeholders only.

## Neo4j

```bash
docker compose up -d     # start; wait until the container is "healthy"
docker compose down      # stop; data is kept in the volume
docker compose down -v   # stop and DELETE all graph data
```

Neo4j Browser: http://localhost:7474 (user `neo4j`, password from `.env`). Both ports are bound to `127.0.0.1` only.

## Checks

Run these before every push. CI runs the same commands (`.github/workflows/ci.yml`).

```bash
uv run ruff check .
uv run ruff format --check .      # fix with: uv run ruff format .
uv run mypy ingest resolve eval tests
uv run pytest
```

All four must pass. A red CI run is fixed before new work starts.

## Rules

1. **No ground truth in `resolve/`.** The ground truth lives in `eval/ground_truth/`. Nothing under `resolve/` may reference it, because the resolvers must not see the answers. CI fails on any match.
2. **Tests first where it is cheap.** Write the test, then the code, especially for parsers, edge creation and metrics. Python is not the author's strongest language (ADR 0004); tests and types are the safety net.
3. **Type everything.** mypy runs in strict mode. If a third-party import is too noisy, relax that one module, not the whole project.
4. **Decisions get an ADR.** A change to the technology, scope or evaluation approach is written as a new file in `docs/adrs/` (next free number, same sections as the existing ones: Context, Options, Decision, Consequences). Do not edit an accepted ADR; supersede it with a new one.
5. **No secrets in Git.** Never commit `.env`, keys, tokens or cloud credentials. If a secret was pushed, rotate it; removing it from the history is not enough.
6. **Keep the docs in step.** If a change affects the schema, the architecture or the evaluation plan, update `docs/` in the same commit.

## Commits

Small commits, one change each. Message format: `type: short summary` in the imperative, with a type such as `feat`, `fix`, `docs`, `test`, `ci` or `chore` (for example `ci: add leakage check for resolve/`). Work on `main` or on short-lived branches; either is fine for a single developer, as long as CI is green before a sprint ends.

## Layout

| Folder | Content |
|---|---|
| `ingest/` | Cartography modules and custom ingestion (findings, SBOM) |
| `resolve/` | Baseline resolver and LLM matcher |
| `eval/` | Evaluation runs, metrics, ground truth (`eval/ground_truth/`) |
| `infra/` | Testbed infrastructure (CI to ECR to ECS) |
| `docker/` | Compose file for local Neo4j |
| `tests/` | Tests |
| `docs/` | Scope, schema, architecture, evaluation plan, ADRs |
