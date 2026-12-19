# Scope

Status: DRAFT. §1–2 reviewed and locked. §3–7 drafted, awaiting review. §8–9 in progress. Research questions reworded 2026-12-08 (form only, from the thesis chapter 1). Testbed cut to 2 applications and 2 pipeline variants confirmed by Smit 2026-12-19.

---

## 1. Purpose

This project ingests security findings from existing scanners across three layers: source code, SBOM, and deployed cloud resources. It stores them in a graph where nodes are resources and findings attach to them. Findings that share a root cause, meaning an issue that originates in source code or dependencies and reappears in downstream layers, are linked, so a developer sees one root cause instead of independent findings per layer. Links are created first by identifier-based matching (the baseline), then by an LLM that reads resource and finding metadata to link what the baseline misses.

Findings that originate in the cloud layer itself (e.g. an open port) are kept as standalone root causes.

## 2. Research questions

**RQ:** To what extent can a large language model improve on current identifier-based matching to correctly link related security findings across source code, Software Bill of Materials, and deployed cloud resources?

- **SRQ1:** To what extent does identifier-based matching correctly link these findings today?
- **SRQ2:** To what extent can a large language model correctly resolve the links that identifier-based matching misses?

(Wording as in the thesis, section 1.2: open "to what extent" questions without abbreviations. Meaning and scope are unchanged from the earlier yes/no form. A "no improvement" result is still a valid answer; see §6.)

**Resolve.** To resolve a pair of findings from different layers means: take the metadata of both findings and of the resources they belong to, and decide whether they come from the same root cause. If so, create an edge from the origin finding (where the issue first appears, in the code) to the related finding (the same issue appearing later, in the SBOM or the cloud). Each edge carries a confidence score and the evidence behind the decision.

### Graph model (agreed so far)

One graph. Two node types and three edge kinds:

- Nodes: **resources** and **findings**
- Resource → resource: how resources relate (e.g. repo → image → service)
- Resource → finding: a finding attaches to its resource
- Finding → finding: same root cause, from origin finding to related finding (**this is what the resolver creates**)

Order of the layers: source code → SBOM → deployed cloud. The origin is where an issue first appears; related findings are the same issue appearing later in that order.

### Decisions so far

- Link type is **same root cause**, not just identical duplicates, and not causal chains.
- Each layer fixes the issue on its own; fixing is **not** part of this research.
- Baseline is **identifier-based matching as we implement and document it**.
- SRQ2 covers links the baseline **misses**. Correcting links the baseline gets wrong is out of scope. SRQ1 still reports how often the baseline is wrong; this is noted as a limitation.
- Ground truth: **seed known origins in a testbed** whose lineage is known by construction. Ground truth must include negative examples (findings that must not be linked), used to measure precision of links the LLM adds.
- **Cross-layer origins are vulnerable dependencies declared in the repository's manifest** (identified by CVE ID and package name and version). Nothing else is an origin in this version.
- Cloud-originating findings (e.g. open port) have no upstream origin and are standalone. They serve as negative examples.
- Code flaws (e.g. SQL injection) are **standalone findings**: ingested and used as negatives, not linked across layers.
- Standalone findings are **tracked but not studied**: they are stored in the graph (a finding with no root-cause edge) and used as negatives, but analysing or prioritising them is not part of the research.
- Scanners: **Dependabot** (dependency alerts), **Semgrep** (code flaws), **Syft → Grype** (SBOM), **AWS Inspector** (cloud).
- Source-code layer: one node type, the **GitHub repository and its commits**. Scans run in CI on push or pull request.
- The unit of a correct link is a **directed edge from origin finding to related finding** (see §6).
- Metrics are **recall and precision** (see §6).
- The testbed is built on **established vulnerable-by-design applications** rather than self-written apps (see §6).

## 3. Entities in scope (DRAFT)

| Layer | Node types | Scanner (produces findings) | Example finding | How it connects to the next layer |
|---|---|---|---|---|
| Source code | GitHub repository, commit | Dependabot (vulnerable dependencies); Semgrep (code flaws, standalone only) | Dependabot: "Repo `orders-service` uses library X 1.2, which has CVE-A". Semgrep: "SQL injection in `search.py`" (standalone) | CI builds the repo into a container image pushed to the registry |
| SBOM | SBOM document, component | Syft (generates SBOM) → Grype (scans it) | "Component X 1.2 in the SBOM has CVE-A" | The SBOM describes the contents of that image |
| Cloud (AWS) | Registry image (ECR), running service (ECS) | AWS Inspector | "Image `acme/ord-svc` contains X 1.2 with CVE-A" (finding attaches to the **image**) | n/a (last layer) |

The running service is a resource node that carries lineage (which image it runs) but not a finding of its own in scope. Findings attach to the image.

**Why the research is non-trivial.** Identifiers can differ across layers: the repo is `orders-service`, the image is `acme/ord-svc`, the running service is `prod-api-2`. The baseline cannot connect these by name. The "how it connects" column records what real information links one layer to the next; this is the evidence both the baseline and the LLM use.

**Worked example (one seeded origin).** One vulnerable library (CVE-A) in the repo produces three findings: the Dependabot alert, the SBOM component finding, and the Inspector finding on the image. These are one root cause and three findings.

## 4. Cross-layer links (DRAFT)

The resource-to-resource links the baseline follows, and the identifiers it matches on. Strength: **Exact** = matches mechanically; **Partial** = works only if a convention is followed; **Weak** = names or timing only (where the LLM may add value).

| # | Link | Identifiers available | Strength | What could go wrong |
|---|---|---|---|---|
| L1 | Repo → image | Build provenance attestation, or OCI labels (`org.opencontainers.image.source`, `.revision`) | Exact (if the pipeline sets them) | Not set; many pipelines never set them |
| | | Commit SHA in the image tag (`ord-svc:3f9a1c2`) | Exact (if used) | Image tagged `latest`; tags are mutable and can be moved |
| | | Registry repository named in the CI workflow file; IAM role trust policy naming the repo | Partial | Registry name differs from repo name; one repo builds several images |
| | | Name similarity; image push time shortly after a commit or workflow run | Weak | Ambiguous with several repos or builds close together |
| L2 | Image → SBOM | Image digest recorded in the SBOM's source metadata | Exact | SBOM generated from the repo lockfile instead of the image (no digest); image rebuilt after the SBOM (digest changed); SBOM stored with no pointer to the image |
| L3 | Image → running service | Task definition's image URI or digest; digest the running task actually resolved | Exact | Task definition uses a mutable tag that has since moved; several containers per task |
| | | Resource tags on the service or task definition (e.g. repo, commit) | Partial | Tags not set or inconsistent |
| | | Service name | Weak | `prod-api-2` says nothing about the repo or image |
| L4 | Finding ↔ finding | CVE ID + package name + version | Exact when all agree | Dependabot reports the declared version (possibly a range) while Grype and Inspector report the installed version; package naming differs between tools; advisory aliases (GHSA vs CVE) |

Notes:
- Which identifiers are present depends on how the pipeline is configured. In the testbed this is a controlled variable: vary what is present (labels on or off, tag `latest` or commit SHA) to measure how the baseline and the LLM each degrade (see §6).
- All identifiers above are to be confirmed against real data in a verification spike at the start of Sprint 1 (build a small repo through CI → ECR → ECS and inspect the real metadata).

## 5. Out of scope (parked, not rejected)

- Fixing and remediation workflows
- Evidence and reporting layers, CRA mapping
- Exposure / attack-path analysis (e.g. an open port exposing a vulnerable service; a credential granting access to a cloud resource)
- Hardcoded credentials as a cross-layer origin: needs a cloud-side finding about the same credential (e.g. IAM Access Analyzer or Security Hub), a second cloud scanner and a second set of seeded cases. Credentials stay standalone findings for now.
- Base-image vulnerabilities as an origin: Dependabot does not see them (as far as we know), so they have no source-code finding to originate from
- Causal chains between findings
- Correcting links the baseline gets wrong
- Analysing, prioritising or triaging standalone findings (they are stored, not studied)
- Scanning unpushed local code on the developer machine (pre-push hooks): no stable identifiers, and a blocked push never reaches later layers; equivalent scans can run in CI on push
- Other adapters (MongoDB, DNS, Terraform, Wiz) and other clouds

## 6. Success criteria (DRAFT)

### Unit of a correct link

A link is a **directed edge from the origin finding to a related finding**. A root cause with k related findings contributes k edges, each starting at the origin (e.g. Dependabot alert → SBOM finding, Dependabot alert → Inspector finding). Edges between two related findings are not scored separately. Results are reported per edge type (code → SBOM, code → cloud).

### Ground truth

- Determined by **how the testbed is constructed** (the lineage repo → image → service is known because we build and deploy it). It is **never** derived by matching CVE IDs or package names, because that is the key the baseline uses and the baseline would then score trivially.
- Includes **negatives**: standalone findings (code flaws, cloud-originating findings) and **look-alikes**, e.g. the same CVE present in two different apps, where the resolver must link to the correct app's repository.

### Metrics

- **Recall:** of the true links, how many were found.
- **Precision:** of the links created, how many are true.
- Reported per pipeline variant (see Testbed) and across confidence thresholds.
- Secondary: accuracy of the resource-to-resource lineage links (L1–L3), to explain why finding links are missed; LLM cost and latency per link; calibration of the confidence score.

### Answering the research questions

- **SRQ1:** recall and precision of the baseline over the full ground truth.
- **SRQ2:** (a) the share of baseline-missed links the LLM recovers, (b) the precision of the links the LLM adds, (c) combined recall and precision.
- **"Improve":** combined recall is higher than the baseline's, and the precision of LLM-added links is at or above a **precision floor**. The floor is fixed after a pilot run and **before** the final evaluation, and the trade-off is also reported across confidence thresholds. "No improvement" is a valid result.

### Testbed

- Subject applications are **established vulnerable-by-design applications**, not self-written apps, to make the results credible and comparable. Candidates: e.g. OWASP Juice Shop (Node), WebGoat (Java), and one Python application (to be chosen). Two are used (see Size). They already contain known vulnerable dependencies; specific vulnerable versions can be pinned as additional seeds.
- The CI → ECR → ECS pipeline around them is built by us, so lineage is known by construction.
- **Size (confirmed by Smit 2026-12-19):** **2 applications** in different ecosystems (different package naming conventions also stress L4) and **2 pipeline variants**, identifier-rich (labels, provenance, commit SHA tags) and identifier-poor (`latest` tags, no labels). That gives 4 testbed runs (2 × 2), plus negatives in roughly the same number as true links.
- AWSGoat (vulnerable-by-design AWS infrastructure) is a candidate for the deployment side only if its container (ECS) part fits this pipeline; to verify in Sprint 1. It is built to train on web-application risks and misconfigurations, not to provide labelled cross-layer links.
- No existing benchmark with labelled cross-layer finding links was found. The labelled testbed and its scripts are therefore published for reproducibility and are themselves a contribution. This is **not** an established standard benchmark and must not be described as one.

## 7. Assumptions and constraints (DRAFT)

- AWS only; single tenant; scanners accessed read-only.
- Thesis timeline: October 2026 to April 2027 (about 22 working weeks after holidays). Planning date for submission: 2027-03-31; final results by 2027-03-12 (see `timeline.md`).
- **Weekly capacity: 15 hours per week (current estimate).** This is a working assumption and may change in the future; it is to be recalibrated after Sprint 1 by comparing actual hours against the estimates. At 15 hours the total is about 330 hours, of which about 150 go to writing and about 20 to buffer, leaving about 160 hours for building (the full plan needs about 250).
- **Cut order if capacity or estimates do not hold** (the core is never cut: testbed with ground truth, baseline, LLM matcher, evaluation):
  1. Sprint 6 hardening (keep the evaluation itself; a quick check only if time allows, no fixed deadline)
  2. ~~Testbed from 3 applications to 2~~ **Applied 2026-12-19:** the testbed has 2 applications
  3. ~~Pipeline variants from 3 to 2~~ **Applied 2026-12-19:** 2 pipeline variants
  4. Secondary metrics (cost, calibration)
  
  Items 2 and 3 are now the plan, not a fallback. Further cuts start at item 1 and item 4; if that is not enough, the next candidate is the number of scanners (see `timeline.md`).
- LLM output is non-deterministic: repeat runs and report variation.

**Limitations to state in the thesis**
- The testbed pipelines are built by us and may be cleaner or messier than real pipelines. Mitigation: vary the pipeline variants; add one real-world check verified by hand if possible.
- The baseline is our own implementation of identifier-based matching, not a commercial tool.
- Links the baseline gets wrong are measured (SRQ1) but not corrected.
- Dependabot reports declared dependency versions; Grype and Inspector report installed versions.
- Dependabot alerts describe the repository's default branch, not a specific commit. If an image was built from an older commit, the alert and the image can describe different versions of the code. The testbed builds images from the default-branch head so that they correspond; the older-commit case is parked (a possible extra testbed variant if time allows).
- The testbed is small (2 applications, 2 pipeline variants); results are indicative, not statistically conclusive.
- Results are confined to AWS (ADR `0005`).

## 8. Glossary

- **Root cause / origin finding:** the finding where an issue first appears, in the earliest layer (here: a vulnerable dependency in the repository).
- **Related finding:** the same issue appearing in a later layer (SBOM, cloud).
- **Standalone finding:** a finding with no root-cause edge to any other finding.
- **Resolve:** see §2.
- **Baseline:** identifier-based matching as implemented in this project.
- **Ground truth:** the set of true origin → related links (and negatives), determined by how the testbed is constructed.
- **Precision floor:** the minimum precision of LLM-added links for a result to count as an improvement.

## 9. Open questions

- Does AWS Inspector report which running service uses a scanned image, or must that link come from Cartography's AWS data? To verify in Sprint 1.
- Does Cartography have native modules for Inspector, Semgrep and Dependabot alerts? To verify in Sprint 1. (Its README also lists a Trivy module for ECR images and an AIBOM module; check whether they change the ingestion plan.)
- Which two applications form the testbed (different ecosystems), and does AWSGoat's container part fit? (Sprint 1 and 3)
- Which LLM and prompt design for the semantic matcher? (Sprint 5)
- Is the 15 hours per week capacity still right after Sprint 1? (recalibrate)
- ~~Confirm the proposed cuts (2 applications, 2 pipeline variants)~~ **Confirmed by Smit 2026-12-19**, §6 and §7 updated.