# Graph schema

Status: DRAFT. §1 to §3, §5 and §6 agreed (conventions, all eight node types, resource edges, the resolver's edge, ground truth). Worked example (§7) drafted, awaiting review. Open questions in progress. Updated 2027-01-01 after the Cartography module check (`docs/cartography-modules.md`): Semgrep findings attach to the Repository, Grype needs a custom module, and the Cartography sources are noted per node.
Depends on: `scope.md`.

---

## 1. Conventions

### Decisions agreed

- **One graph.** Resources and findings are both nodes. A finding attaches to the resource it was found on.
- **A CVE is a property, not a node.** Findings carry `cve_id` as a property. Nothing in the schema connects two findings by CVE; only the resolver creates links. (A shared CVE node would pre-join the findings and do the baseline's work.)
- **One `Finding` label** for all scanners, with `layer` and `source_tool` properties (e.g. `dependabot`, `semgrep`, `grype`, `inspector`). Not one label per scanner.
- **Ground truth lives outside the graph**, as a separate file keyed by finding ID. The resolver, especially the LLM, must never be able to read the answer key. The evaluation script reads the file separately and compares it with the predicted edges.
- **Predicted edges carry a `run_id` and a `method`** (`baseline` or `llm`), so repeated runs of the non-deterministic LLM can be kept side by side and compared instead of overwritten.
- **Stable finding IDs.** A finding's `id` is a hash of `source_tool`, `resource`, the vulnerability key (CVE ID, or rule ID for tools without CVEs) and, where the tool reports them, `package`, `version` and `location`. Anything that can change between runs (severity, status, timestamps) is excluded, so the ID stays identical across runs and the ground-truth file keeps matching. The scanner's own ID is kept separately as `native_id`.
- **Cartography's own node types are mapped, not copied** (2027-01-01). Cartography stores Dependabot alerts, Semgrep findings, Inspector findings and Syft packages under its own labels (for example `GitHubDependabotAlert`, `SemgrepSASTFinding`, `AWSInspectorFinding`, `SyftPackage`). The resolver works on our `Finding`, `Component` and other labels; how the mapping is done (a normalising step after ingestion, or Cartography's labels used directly) is decided in the Sprint 1 spike.

### To define

- Naming conventions for labels, properties and edge types.
- Timestamps and sync handling (e.g. Cartography's `lastupdated`).

## 2. Node types

Each entry: what it is, how it is identified, other properties, and where it comes from. "To confirm" items are verified in Sprint 1. Source notes marked "docs" come from the Cartography documentation (read 2027-01-01) and are not yet confirmed in a real graph.

### Repository

- A GitHub repository (the source code project).
- Identified by: GitHub repo ID (also `full_name`, e.g. `acme/orders-service`).
- Properties: `description`, `topics`, `default_branch`.
- Source: Cartography GitHub module (`GitHubRepository`, docs).

### Commit

- A snapshot of a repository.
- Identified by: `sha`.
- Properties: `committed_at`, `message`.
- Belongs to a Repository. Has BuildFile nodes.
- Source: GitHub. **Cartography's schema has no commit node** (docs; it only links users to repositories with `COMMITTED_TO`), so commits are likely custom ingestion (to confirm in the spike).

### BuildFile

- A CI workflow file or a Dockerfile **as it existed at a specific commit**. Contents can change between commits, so they are versioned per commit rather than stored on the Repository.
- Identified by: commit `sha` + `path`.
- Properties: `kind` (`workflow` or `dockerfile`), `path`, `content`, `content_hash`.
- Belongs to a Commit.
- Why it exists: evidence for the repo → image link (L1) and the image → service link (L3). A workflow names the registry repository and the deploy target; a Dockerfile shows the base image and which image a repo builds. The resolver needs the contents, not just the path.
- Contents are fetched only for the commits we ingest (the commits that built an image, plus the default-branch head).
- Source: GitHub, likely custom ingestion (to confirm whether Cartography provides it; the docs list workflows as `GitHubWorkflow`, which may not hold file contents per commit).

### Image

- A container image in the registry (ECR).
- Identified by: `repository_uri` + `digest`. The digest is a hash of the image content (`sha256:…`); it changes if the image changes, unlike a tag, which is a movable name. A digest alone is not enough, because the same digest can appear in more than one repository.
- Properties: `tags` (recorded with the last-synced time, since tags move), `labels` (OCI labels such as source repo and commit; evidence for link L1), `created_at` (build time), `pushed_at`, `architecture`.
- Source: Cartography AWS ECR module (`AWSECRImage`, docs; the digest and tag properties are to confirm).

### SBOM

- The SBOM document, one node per generation. The libraries it lists are separate Component nodes.
- Identified by: `subject_ref` + `generated_at`. The CycloneDX serial number is kept as a property only, as it is not stable across generations.
- Properties: `serial_number`, `format`, `tool`, `tool_version`, `subject_type` (image or repository), `subject_ref` (the image digest or commit it was generated from; evidence for link L2, where it is sometimes missing).
- Source: Syft. **Cartography's Syft module has no SBOM document node and no digest property** (docs, and a local test on 2027-01-01 that produced only `SyftPackage` nodes). The SBOM node and the `DESCRIBES` edge are therefore created by us. How Cartography chooses the image for a Syft report is to confirm.

### Component

- A library at a specific version listed in an SBOM.
- Identified by: `purl` (package URL), a standard way to write package, version and ecosystem together, e.g. `pkg:pypi/requests@2.19.0`.
- Properties: `name`, `version`, `ecosystem`.
- Source: the Syft SBOM. Cartography loads it as `SyftPackage` (fields: id, name, version, purl, type, language, normalized_id; docs and local test).

### Service

- A running service in ECS. It carries lineage (which image it runs) but no finding of its own in scope; findings attach to the Image.
- Identified by: the service **ARN**. The ARN stays the same when the service is redeployed with a different image, which is why the image reference cannot be the identifier.
- Properties: `name`, `cluster`, `tags` (resource tags such as repo or commit; "Partial" evidence for link L3), `task_definition` (ARN, kept as a property, no separate TaskDefinition node), `image_ref_declared` (the image URI or tag named in the task definition), `running_image_digests` (the digests the running tasks actually resolved; a service can run more than one container), `last_deployed_at` (weak timing evidence), `last_synced`.
- Image reference and digests are **properties, not identity**: they change with every deployment. The edge from Service to Image (L3) is created by matching `running_image_digests` against Image digests.
- Source: Cartography AWS ECS module (docs: `AWSECSService -HAS_TASK-> AWSECSTask -HAS_CONTAINER-> AWSECSContainer -HAS_IMAGE-> AWSECRImage`). The container-to-image edge is observed data; whether it carries the digest the task actually resolved is to confirm.

### Finding

- A security issue reported by a scanner, attached to the resource it was found on.
- Identified by: the stable `id` defined in §1.
- Properties:
  - `layer` (code, sbom, cloud), `source_tool` (dependabot, semgrep, grype, inspector), `category` (dependency or code_flaw)
  - `cve_id` (empty for Semgrep), `advisory_ids` (e.g. GHSA IDs, to handle aliases), `rule_id` (Semgrep only)
  - `package`, `version`, `version_kind` (declared or installed), `fixed_version`
  - `location` (file and line for code; file path inside the image for installed packages)
  - `severity` (normalised) and `severity_raw`
  - `first_seen`, `last_seen`, `status`
  - `native_id` (the scanner's own ID), `raw` (the original scanner output, kept as evidence for the LLM)
- Attaches to:

  | Scanner | Attaches to | Notes |
  |---|---|---|
  | Dependabot | Repository | The alert describes the default branch, not a specific commit. The manifest path goes in `location`. Cartography: `GitHubDependabotAlert -FOUND_IN-> GitHubRepository` (docs). |
  | Semgrep | **Repository** (changed 2027-01-01, was Commit) | Cartography attaches Semgrep findings to the repository (`-FOUND_IN->`). The commit SHA is kept as a `commit_sha` property if the report provides it (to confirm). File and line go in `location`. |
  | Grype | Component | The vulnerable library as listed in the SBOM. **Custom ingestion**: Cartography has no Grype module (decided by Smit 2027-01-01). |
  | Inspector | Image | Only package-vulnerability findings are ingested (proposed default, to confirm); other Inspector finding types are out of scope. Cartography: `AWSInspectorFinding` affecting the ECR image (docs; to confirm in the graph). |

- `version_kind` matters because Dependabot reports the **declared** version (possibly a range) while Grype and Inspector report the **installed** version (see `scope.md` §4, L4).
- Source: Cartography modules for Dependabot, Semgrep and Inspector; a **custom Grype module**. Properties to confirm in the spike.

## 3. Resource edges

Two kinds of edges:

- **Observed:** a scanner or API states the relationship outright. It is certain, and no inference is needed.
- **Inferred (lineage):** the cross-layer links L1–L3 from `scope.md` §4. The baseline matches identifiers and the LLM fills in what the baseline misses. These edges are scored as the secondary lineage-accuracy metric (`scope.md` §6).

### Observed edges

| Edge | Direction | Notes |
|---|---|---|
| `OF_REPOSITORY` | Commit → Repository | |
| `HAS_BUILD_FILE` | Commit → BuildFile | |
| `LISTS` | SBOM → Component | |
| `HAS_FINDING` | Repository, Component or Image → Finding | Attachments as in §2 (Semgrep moved from Commit to Repository on 2027-01-01) |

Observed edges carry only a sync timestamp (`last_synced`).

### Inferred edges (lineage)

| Edge | Direction | Link | Notes |
|---|---|---|---|
| `BUILT_INTO` | Repository → Image | L1 | At repository level. Optional `commit_sha` property when the commit is known. |
| `DESCRIBES` | SBOM → Image **or** Repository | L2 | The target follows the SBOM's `subject_type`: an SBOM generated from an image points to the Image; one generated from a lockfile points to the Repository. Both cases are supported. |
| `RUNS` | Service → Image | L3 | Exact when `running_image_digests` matches an Image digest. Cartography's ECS data already contains a container-to-image edge, so this link is partly observed (see open questions). |

Every inferred edge carries: `method` (`baseline` or `llm`), `confidence` (0–1), `evidence` (what the decision rested on), `run_id`, `created_at`. Baseline edges additionally carry `identifier_type` (which identifier matched, e.g. digest, label, tag, workflow file, resource tag), so it is visible which identifiers work and which do not.

Chain used for root-cause decisions, for an SBOM generated from an image: Repository → (`BUILT_INTO`) → Image ← (`DESCRIBES`) ← SBOM → (`LISTS`) → Component → (`HAS_FINDING`) → Finding. For an SBOM generated from a lockfile, the SBOM connects to the Repository directly and reaches the Image only through the Repository.

## 4. Finding properties

See Finding in §2.

## 5. The resolver's edge

**`SAME_ROOT_CAUSE`**, the finding-to-finding link the research is about.

- **Direction:** origin finding → related finding. The origin is a Dependabot alert (code layer); the related findings are the Grype finding (SBOM layer) and the Inspector finding (cloud layer). One root cause with two related findings gives two edges: Dependabot → Grype and Dependabot → Inspector. Edges between two related findings are not stored (`scope.md` §6).
- **Absence of an edge** means the finding is standalone or was not linked. Edges are never overwritten: each run writes its own edges under its `run_id`, and the evaluation selects by `run_id` and `method`.

### Properties

| Property | Meaning |
|---|---|
| `method` | `baseline` or `llm` |
| `confidence` | 0–1, see the confidence rule below |
| `evidence` | Structured: the fields that matched (CVE or advisory ID, package, version), the lineage edges used (by ID), and for the LLM a short rationale |
| `run_id`, `created_at` | As on every predicted edge |
| `match_basis` | Baseline only: which comparison decided it (e.g. `cve_id`, `advisory_id`, `package+version`) |
| `model`, `prompt_version` | LLM only, for reproducibility |

### How the resolver decides

**Baseline (exact rules):**
1. **Lineage:** is there a path through the §3 edges connecting the two findings' resources (e.g. Repository → Image ← SBOM → Component)?
2. **Finding match:** do they share a vulnerability identity (`cve_id` or any of `advisory_ids`), the same package, and a compatible version? When `version_kind` differs, check that the installed version falls inside the declared range.
3. If both hold, create the edge. Baseline confidence is a fixed value per rule type (to define).

**LLM:** runs only on what the baseline did not link (SRQ2). It reads both findings' `raw` fields, the resources' metadata, the BuildFile contents and the lineage edges (including inferred ones with their confidence), and returns a decision, a confidence and a rationale.

**Where the LLM adds value:** not in the CVE comparison, which is nearly exact once IDs line up, but (a) in lineage, where a missing identifier means there is no repository → image edge and the baseline never reaches step 2, and (b) in gaps in the finding match, such as different IDs for the same issue that no alias covers, or package names that differ between tools.

### Confidence rule

A finding edge must not look more certain than the lineage it rests on:

```
edge confidence = lowest of
   the finding-match confidence
   and the confidence of every lineage edge on the path
```

The alternative, multiplying the confidences, was rejected: the steps are not independent and LLM-reported numbers are not calibrated probabilities. Whether the scores carry meaning is checked in the evaluation by reporting precision at different confidence thresholds (`scope.md` §6).

## 6. Ground truth

The answer key the evaluation scores the resolver against. It lives outside the graph (§1).

### Format

- **JSON**, validated against a JSON Schema (written in Sprint 3). JSON was chosen over YAML because YAML guesses types and can silently misread values that are common here (hashes, IDs, version numbers such as `1.10`, all-digit short commit SHAs). JSON is also built into Python and easy to generate from a script.
- JSON has no comments, so each entry has a **`note`** field for annotations.

### One file per testbed run

A run is one app built with one pipeline variant. It has to be per run because finding IDs include the image digest, and every rebuild produces a new one.

### Contents

- **Lineage:** the true repository → image, SBOM → subject and service → image links, taken from the testbed's own build records. Used for the secondary lineage-accuracy metric.
- **Root causes:** one entry per seeded origin, with the seeded dependency (as a purl), the origin finding ID and the related finding IDs with their layers.
- **Negatives:** standalone findings (code flaws, cloud-originating findings) and look-alikes (e.g. the same CVE in a different app), each with a reason.

Illustrative structure (final field names are fixed with the JSON Schema):

```json
{
  "run": {"app": "...", "pipeline_variant": "...", "built_at": "..."},
  "lineage": [
    {"from": "repo:...", "to": "image:...", "edge": "BUILT_INTO"},
    {"from": "sbom:...", "to": "image:...", "edge": "DESCRIBES"},
    {"from": "service:...", "to": "image:...", "edge": "RUNS"}
  ],
  "root_causes": [
    {
      "id": "RC-001",
      "seeded_dependency": "pkg:pypi/requests@2.19.0",
      "origin_finding": "<finding id>",
      "related_findings": [
        {"id": "<finding id>", "layer": "sbom"},
        {"id": "<finding id>", "layer": "cloud"}
      ],
      "note": ""
    }
  ],
  "negatives": [
    {"finding": "<finding id>", "reason": "code_flaw | cloud_origin | look_alike", "note": ""}
  ]
}
```

### How it is built

A script generates the file from the testbed's build records and the seeded dependencies, then it is reviewed by hand. The script locates the concrete findings from facts known by construction (the image digest from the build record, the seeded package), **never** by applying the resolver's matching rules. Otherwise the baseline would score trivially (`scope.md` §6).

### Leakage rule

- The file lives in `eval/ground_truth/`.
- The resolver code (`resolve/`) must not reference that path. A test in CI fails if it does.
- Only the evaluation script reads the file. It is never loaded into the graph.

## 7. Worked example (DRAFT)

The CVE-A example from `scope.md` §3 as concrete nodes and edges. All values are illustrative; real finding IDs are hashes (§1). It uses the **identifier-poor** pipeline variant: the image is tagged `latest`, has no labels, and the workflow file names the registry repository through a variable, so exact matching on it fails.

### Nodes

| Node | Key values |
|---|---|
| **Repository** | `acme/orders-service`, `default_branch: main` |
| **Commit** | `sha: 3f9a1c2` |
| **BuildFile** (workflow) | `.github/workflows/build.yml` at `3f9a1c2`; pushes to a registry repository given by a variable, deploys to `prod-api-2` |
| **BuildFile** (Dockerfile) | `Dockerfile` at `3f9a1c2` |
| **Image** | `…/ord-svc` + `sha256:9f2c…`; `tags: [latest]`; `labels: {}` |
| **SBOM** | `subject_type: image`, `subject_ref: sha256:9f2c…`, tool Syft |
| **Component** | `purl: pkg:pypi/requests@2.19.0` |
| **Service** | ARN `…:service/prod-cluster/prod-api-2`; `running_image_digests: [sha256:9f2c…]`; `image_ref_declared: …/ord-svc:latest` |
| **Finding F1** | Dependabot, layer `code`, `cve_id: CVE-A`, `advisory_ids: [GHSA-…, CVE-A]`, `package: requests`, `version: >=2.0,<3`, `version_kind: declared` |
| **Finding F2** | Grype, layer `sbom`, `cve_id: CVE-A`, `package: requests`, `version: 2.19.0`, `version_kind: installed` |
| **Finding F3** | Inspector, layer `cloud`, `cve_id: CVE-A`, `package: requests`, `version: 2.19.0`, `version_kind: installed` |
| **Finding F4** | Semgrep, layer `code`, `rule_id` for SQL injection, `location: search.py:42` (standalone) |

### Observed edges

- Commit `3f9a1c2` → `OF_REPOSITORY` → Repository
- Commit → `HAS_BUILD_FILE` → both BuildFile nodes
- SBOM → `LISTS` → Component
- `HAS_FINDING`: Repository → F1, Component → F2, Image → F3, Repository → F4

### Inferred lineage edges (one run)

| Edge | Method | Confidence | Evidence |
|---|---|---|---|
| SBOM `DESCRIBES` Image | baseline | 1.0 | `identifier_type: digest`; the SBOM's `subject_ref` equals the Image digest |
| Service `RUNS` Image | baseline | 1.0 | `identifier_type: digest`; `running_image_digests` contains the Image digest |
| Repository `BUILT_INTO` Image | **llm** | 0.8 | No labels, tag is `latest`, and the workflow's registry name is an unresolved variable, so the baseline finds nothing. The LLM infers the link from the workflow and Dockerfile contents, the service name in the deploy step, and the image push time shortly after the commit. |

### Finding edges (`SAME_ROOT_CAUSE`)

| Edge | Method | Confidence | Why |
|---|---|---|---|
| F1 → F2 | llm | 0.8 | Path: Repository → `BUILT_INTO` → Image ← `DESCRIBES` ← SBOM → `LISTS` → Component → F2. Finding match is exact: same `cve_id`, same package, installed `2.19.0` lies inside the declared range. Lowest confidence on the path is 0.8. |
| F1 → F3 | llm | 0.8 | Path: Repository → `BUILT_INTO` → Image → F3. Same finding match. Lowest confidence on the path is 0.8. |

F4 has no `SAME_ROOT_CAUSE` edge: it is standalone.

**What the baseline would have done:** it creates the two digest-based lineage edges, but has no `BUILT_INTO` edge, so there is no path from F1 to F2 or F3 and it creates no finding edges. Both links are missed. This is the SRQ2 case: the LLM recovers them.

(Assumption in this example: a finding edge is labelled `llm` when any lineage edge on its path was created by the LLM. See open questions.)

### Matching ground-truth entry

- `RC-001`: `seeded_dependency: pkg:pypi/requests@2.19.0`, `origin_finding: F1`, `related_findings: [F2 (sbom), F3 (cloud)]`
- Negative: F4, `reason: code_flaw`

### What the example checks

All eight node types (§2), all seven resource edge types (§3) and `SAME_ROOT_CAUSE` (§5) are used, and nothing in the example needs a node or edge that the schema doesn't define.

## 8. Open questions

- Which properties do Cartography's GitHub (Dependabot alerts), Inspector and Semgrep modules provide, and does the Syft module link a report to an image? The module check (`docs/cartography-modules.md`, 2027-01-01) answers what exists; the properties are verified in the Sprint 1 spike.
- Label mapping: are Cartography's own labels (`SyftPackage`, `AWSECRImage`, `GitHubDependabotAlert` and so on) used directly by the resolver, or copied to our `Component`, `Image` and `Finding` nodes by a normalising step? (Sprint 1)
- Cartography already creates some lineage edges (ECS container `HAS_IMAGE` ECR image, so Service → Image is observed). Decide whether the resolver may reuse them or must build its own predicted edges, so the evaluation stays fair. The testbed must still vary this link (for example mutable tags). (Sprint 1)
- Commits: Cartography has no commit node. Write custom commit ingestion, or attach BuildFile to the Repository and keep only the SHA as a property? (Sprint 1)
- How is the SBOM → image link (L2) created? Syft packages carry no digest and there is no SBOM document node. (Sprint 1)
- Does a later Cartography sync (with its cleanup jobs) delete our custom `SAME_ROOT_CAUSE` edges? (Sprint 1)
- Which commits get BuildFile contents fetched? Current assumption: the commits that built an image, plus the default-branch head.
- Confirm that only package-vulnerability findings are ingested from Inspector.
- Which pairs of findings does the LLM see? Sending every origin against every downstream finding grows quickly. To design in Sprint 5.
- Baseline confidence values per rule type.
- Method label of a finding edge whose lineage path includes an LLM-made edge. Proposed: `llm` (used in §7). To confirm.
- JSON Schema for the ground-truth file. (Sprint 3)
- How look-alike negatives are chosen in the testbed (e.g. the same vulnerable library in two apps). (Sprint 3)
- Dependabot alerts describe the default branch, so an image built from an older commit can differ from what the alert describes. The testbed builds images from the default-branch head; see `scope.md` §7.