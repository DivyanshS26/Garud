# Architecture

Status: DRAFT, for review. Updated 2027-01-01 (Semgrep attaches to the Repository; Grype is a custom module).
Depends on: `scope.md`, `schema.md`, `evaluation-plan.md`, ADRs `0002` to `0005`.

---

## 1. Purpose and scope

This document describes how scanner findings get into the graph, how the Resolve pipeline links them, and how the result is evaluated. It covers only what the thesis builds. The parked items (fixing, reporting, exposure analysis, other clouds, a user interface, multi-tenancy) are out of scope; see `scope.md` §5.

## 2. Overview

The system has two parts, shown in two figures:

- **Testbed and ingestion** (Figure 1): a CI pipeline builds, pushes and deploys vulnerable-by-design applications on AWS. Scanners produce findings along the way. Cartography and custom modules load everything into Neo4j.
- **Resolve and evaluate** (Figure 2): a baseline resolver and an LLM matcher add `SAME_ROOT_CAUSE` edges to the graph. An evaluation script compares those edges with the ground truth.

End to end:

1. The testbed pipeline runs and the scanners report findings.
2. **Ingest:** Cartography and custom modules write resources, findings and observed edges to Neo4j.
3. **Baseline resolver:** creates lineage edges and `SAME_ROOT_CAUSE` edges from identifiers.
4. **LLM matcher:** works on what the baseline did not link.
5. **Evaluate:** compare the edges with the ground truth and compute the metrics.

## 3. Testbed pipeline (Figure 1)

![Testbed pipeline and ingestion](./Pipeline.svg)
*Figure 1: Testbed pipeline and ingestion. Stages run left to right.*

| Stage | What happens | Scanner | Findings attach to |
|---|---|---|---|
| 1. Commit push | A commit is pushed to GitHub | Semgrep scans the commit | Repository |
| 2. Build | The workflow file and Dockerfile (both versioned per commit) drive a Docker build | none | none |
| 3. Image push | The image is pushed to AWS ECR | Inspector scans the pushed image | Image |
| 4. SBOM generated | Syft generates the SBOM from the **pushed image** | Grype scans the SBOM | Component |
| 5. Deploy | The image runs as a service on AWS ECS | none | none |

Outside the pipeline, Dependabot scans the repository's default branch on GitHub and its alerts attach to the Repository.

**Decision: Syft runs on the pushed image.** The SBOM then records the image digest from the registry, so the SBOM → image link (L2) can be matched exactly in the identifier-rich pipeline variant. In the identifier-poor variant the SBOM can instead be generated from the repository lockfile. It then has no digest and `DESCRIBES` points to the Repository (`schema.md` §3), which makes the baseline miss L2 on purpose.

**Decision (2027-01-01): Semgrep findings attach to the Repository.** Cartography's Semgrep module attaches findings to the repository, not to a commit (`docs/cartography-modules.md`). Semgrep still runs in CI at stage 1; the commit SHA is kept as a property if the report provides it. Code flaws are standalone findings and negatives, so nothing in the resolver depends on the commit.

**Decision (2027-01-01): Grype is ingested by a custom Cartography module.** Cartography has modules for Syft, Trivy, Semgrep, Dependabot (inside the GitHub module), ECR, ECS and Inspector, but none for Grype. The Grype module reads the Grype JSON report and attaches each finding to its Component.

The pipeline variants (identifier-rich and identifier-poor, `scope.md` §6) change what identifiers the pipeline leaves behind: labels, provenance, tag style and registry naming.

## 4. Components

| Component | Folder | Does | Reads | Writes |
|---|---|---|---|---|
| Testbed pipeline | `infra/`, workflows in the testbed repos | Builds, pushes and deploys the applications; runs the scanners | Application repositories | Images, SBOMs, scanner output |
| Ingestion | `ingest/` | Cartography plus custom modules (Grype at least) | GitHub, AWS (ECR, ECS, Inspector), scanner output | Nodes and observed edges in Neo4j |
| Neo4j | `docker compose` | Graph store | | |
| Baseline resolver | `resolve/` | Python rule engine over identifiers | Graph | Lineage edges and `SAME_ROOT_CAUSE` edges (`method = baseline`) |
| LLM matcher | `resolve/` | Calls the Anthropic model for what the baseline missed | Graph, baseline edges | Edges with `method = llm`, confidence and rationale |
| Ground-truth generator | `eval/` | Builds one JSON file per testbed run from the build records; reviewed by hand | Build records, seeded dependencies | `eval/ground_truth/` |
| Evaluation script | `eval/` | Computes the metrics | Edges (by `method` and `run_id`), ground-truth files | Metric tables |

## 5. Resolve pipeline (Figure 2)

![Resolve and evaluate](./Resolver.svg)

*Figure 2: Resolve and evaluate.*

1. **Baseline, lineage.** Match identifiers to create the resource edges `BUILT_INTO`, `DESCRIBES` and `RUNS` (links L1 to L3, `scope.md` §4).
2. **Baseline, finding match.** If a lineage path connects the two findings' resources, and they share a vulnerability identity (`cve_id` or an advisory ID), the same package and a compatible version, create the `SAME_ROOT_CAUSE` edge from the origin finding to the related finding.
3. **LLM matcher.** Runs only on what the baseline did not link. It fills lineage gaps (for example a missing `BUILT_INTO` edge) and finding gaps. It reads the raw finding output, the resource metadata, the BuildFile contents and the lineage edges, and returns a decision, a confidence and a rationale.
4. **Evaluate.** Select the edges by `method` and `run_id`, compare them with the ground-truth file and compute the metrics (`evaluation-plan.md`).

Every predicted edge carries `method`, `confidence`, `evidence`, `run_id` and `created_at` (`schema.md` §3 and §5). The confidence of a finding edge is the lowest value among the finding match and every lineage edge on its path.

## 6. Design rules

| Rule | Defined in |
|---|---|
| One graph; resources and findings are nodes; a CVE is a property, not a node | `schema.md` §1 |
| The ground truth lives outside the graph. `resolve/` must not reference `eval/ground_truth/`; a CI check enforces it | `schema.md` §6, ADR `0003` |
| Predicted edges are never overwritten; each run writes under its own `run_id` and `method` | `schema.md` §1 and §5 |
| The LLM works only on what the baseline did not link | `scope.md` §2, `schema.md` §5 |
| Edge confidence is the lowest value on the path | `schema.md` §5 |
| Scanners are accessed read-only; single tenant, AWS only | `scope.md` §7, ADR `0005` |

## 7. Technology

| Area | Choice | Decision |
|---|---|---|
| Language | Python for all own code (`ingest/`, `resolve/`, `eval/`) | ADR `0004` |
| Graph | Cartography with Neo4j | ADR `0002` |
| Cloud | AWS only: ECR, ECS, Inspector | ADR `0005` |
| Scanners | Dependabot, Semgrep, Syft with Grype, Inspector | `scope.md` §2 |
| LLM | Anthropic model through the API | Sprint 5 |
| Local runtime | Docker Compose (Neo4j) | Sprint 0 |
| Quality | `ruff`, a type checker, `pytest`, GitHub Actions CI | Sprint 0 |

## 8. Runtime and deployment

*Proposal, to be confirmed.*

- **Locally:** `docker compose` runs Neo4j. Ingestion, the resolver and the evaluation run as Python commands from the repository; there is no long-running service of our own.
- **On AWS:** only the testbed (CI → ECR → ECS and the scanners). The environment is torn down when idle to keep costs down (ADR `0005`).
- **Secrets:** in a local `.env` that is never committed (`.env.example` shows the variables).

## 9. Open questions

- Which Cartography modules cover each scanner is answered in `docs/cartography-modules.md` (2027-01-01); the properties are verified in the Sprint 1 spike. The Trivy and AIBOM modules do not change the plan (Trivy attaches findings to the image and is not used; AIBOM is not relevant).
- Whether Cartography already creates lineage edges the resolver may reuse (ECS container → ECR image is observed), and whether its sync deletes predicted edges. (Sprint 1, `schema.md` §8)
- How the SBOM → image link (L2) is created, since Cartography's Syft module has no digest and no SBOM document node. (Sprint 1)
- Which pairs of findings the LLM sees, since every origin against every downstream finding grows quickly. (Sprint 5)