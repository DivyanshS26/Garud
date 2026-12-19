# Cross-layer entity resolution for security findings

Master's thesis project (Hochschule Reutlingen, October 2026 to April 2027).

Security scanners report issues per layer: source code, SBOM and deployed cloud. When one vulnerable dependency in a repository shows up as a Dependabot alert, an SBOM finding and a cloud image finding, a developer sees three unrelated findings instead of one root cause.

This project ingests the findings of existing scanners into a graph and links findings that share a root cause. Links are created first by identifier-based matching (the baseline), then by an LLM that reads resource and finding metadata to link what the baseline misses. Both are evaluated against a ground truth from a testbed.

## Research question

**RQ:** To what extent can a large language model improve on current identifier-based matching to correctly link related security findings across source code, Software Bill of Materials, and deployed cloud resources?

- **SRQ1:** To what extent does identifier-based matching correctly link these findings today?
- **SRQ2:** To what extent can a large language model correctly resolve the links that identifier-based matching misses?


## How it works

1. **Ingest.** Findings and resources go into one Neo4j graph through Cartography and custom modules.
2. **Resolve.** The baseline and the LLM add `SAME_ROOT_CAUSE` edges from the origin finding to related findings, each with a confidence score and its evidence.
3. **Evaluate.** Recall and precision of both against the testbed ground truth.

| Layer | Scanner | Attaches to |
|---|---|---|
| Source code | Dependabot (dependencies), Semgrep (code flaws, standalone) | Repository, commit |
| SBOM | Syft (generates the SBOM), Grype (scans it) | Component |
| Cloud (AWS) | AWS Inspector | Image |

The testbed uses established vulnerable-by-design applications deployed through our own CI to ECR to ECS pipeline, so the true links are known by construction.

## Status

Sprint 0 (documentation and repository setup). No runnable code yet.

| Sprint | Goal |
|---|---|
| 0 | Docs and repo |
| 1 | Cartography ingestion, plus verification spike |
| 2 | SBOM ingestion |
| 3 | Testbed and ground truth |
| 4 | Baseline resolver |
| 5 | LLM matcher |
| 6 | Evaluation runs |

## Repository layout

| Path | Content |
|---|---|
| `docs/` | Scope, schema, evaluation plan, architecture, decision records |
| `docs/adrs/` | Architecture decision records |
| `ingest/` | Cartography custom modules and scanner ingestion (Python) |
| `resolve/` | Baseline resolver and LLM matcher (Python) |
| `eval/` | Evaluation scripts and ground truth (Python) |
| `docker/` | Docker Compose file for the local Neo4j |
| `infra/` | Testbed pipeline and AWS infrastructure |
| `tests/` | Tests (pytest) |
| `.github/` | CI workflows |

## Documentation

- [`docs/scope.md`](docs/scope.md): purpose, research questions, entities, links, out of scope, success criteria
- [`docs/schema.md`](docs/schema.md): node types, edges, finding properties, `SAME_ROOT_CAUSE`, ground truth format
- `docs/evaluation-plan.md`: metrics and evaluation design (planned)
- `docs/architecture.md`: the Resolve pipeline (planned)
- Decision records in [`docs/adrs/`](docs/adrs/):
  - 0001 Research methods
  - 0002 Cartography with Neo4j
  - 0003 Ground-truth evaluation
  - 0004 Python for the project's own code
  - 0005 AWS as the only cloud

## Quick start

1. Copy `.env.example` to `.env` and set `NEO4J_PASSWORD` (at least 8 characters). Never commit `.env`.
2. Start Neo4j from the repository root: `docker compose up -d`. Check with `docker compose ps` until it is `healthy`.
3. Open http://localhost:7474 and log in as `neo4j` with your password.
4. Stop with `docker compose down`. Add `-v` to also delete the graph data.

The ingestion, resolver and evaluation commands arrive with the later sprints.

## Out of scope

Fixing and remediation, evidence and reporting, exposure analysis, other clouds, multi-tenancy and a user interface are parked. See `docs/scope.md` §5.