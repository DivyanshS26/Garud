# Cartography modules: what exists and what is missing

Status: DRAFT (Sprint 1, task S1-3). Checked 2027-01-01 against Cartography 0.146.0: the `cartography --help` output, the module schema pages in the Cartography docs, and one local run (Syft file, 15 `SyftPackage` nodes). Everything marked "docs" was read from documentation only and is **not yet confirmed in a real graph**.

## 1. Module table

| Need | Cartography module | What it ingests and what it attaches to | Gap for this project | Verdict |
|---|---|---|---|---|
| Repositories | GitHub | `GitHubRepository`, dependency manifests (`GitHubDependencyGraphManifest`), dependencies (`GitHubDependency`) | No `Commit` node in the schema (only `GitHubUser -COMMITTED_TO-> GitHubRepository`), although `--github-commit-lookback-days` exists | Native for repositories; commits need a check |
| Dependabot alerts | GitHub | `GitHubDependabotAlert -FOUND_IN-> GitHubRepository`; `GitHubDependabotAlert -HAS_VULNERABILITY-> GitHubSecurityAdvisory` | Alert properties (package, version range, CVE or GHSA ID) not read yet | Native; check properties |
| ECR images | AWS (`ecr`) | `AWSECRImage`, repository images (`AWSECRRepositoryImage -IMAGE-> AWSECRImage`), layers | Digest and tag properties not read yet | Native |
| Running services | AWS (`ecs`) | `AWSECSService -HAS_TASK-> AWSECSTask -HAS_CONTAINER-> AWSECSContainer -HAS_IMAGE-> AWSECRImage`; also `AWSECSService -HAS_TASK_DEFINITION-> AWSECSTaskDefinition` | None found in docs | Native; gives the image to service link (L3) as observed data |
| Inspector findings | AWS (`inspector`), marked experimental in the CLI | `AWSInspectorFinding` nodes; the diagram shows `AWSInspectorImageFindings -AFFECTS-> AWSECRImage`. Option `--aws-inspector-ecr-in-use-days` limits findings to images used by an ECS task or EKS pod | Finding properties and exact edge not read yet | Native; check in the graph |
| SBOM packages | Syft (`--syft-source`, local file, folder or S3) | `SyftPackage` (id, name, version, purl, type, language, normalized_id); `DEPENDS_ON` between packages; `SyftPackage -DEPLOYED-> Image` (properties `found_by`, `locations`) | No SBOM document node; no image digest on the package; the local test created no `Image` link because no image node existed | Native, but the SBOM to image link (L2) needs a decision |
| SBOM vulnerabilities (Grype) | None: there is no Grype option in `cartography --help` | n/a | Custom module, or replace Grype | **Custom needed, or decide** |
| Image vulnerabilities (Trivy) | Trivy (`--trivy-source`); expects `trivy --format json --security-checks vuln` | `TrivyImageFinding -AFFECTS-> ECRImage`; `TrivyPackage -DEPLOYED-> ECRImage` | Findings attach to the **image**, not to an SBOM component; the input file naming follows the image URI | Native; differs from our design |
| Code flaws (Semgrep) | Semgrep (`--semgrep-app-token-env-var`, `--semgrep-oss-source`) | `SemgrepSASTFinding`, `SemgrepSCAFinding`, `SemgrepSecretsFinding`, each `-FOUND_IN-> GitHubRepository` | Findings attach to the **repository**, not to a commit; uses Semgrep Cloud data; the credential requirements were not read | Native, with a different attachment point |
| AI components | AIBOM | AI component detections linked to ECR images | Not relevant to the research questions | Not used |

## 2. What this changes

1. **Custom ingestion is smaller than feared.** Repositories, Dependabot, ECR, ECS, Inspector, Syft and Semgrep all have modules. The likely custom work is Grype (or its replacement), the SBOM to image link, and the commit nodes.
2. **Grype decision.** Cartography has no Grype module but has Trivy. Option A: write a Grype module. Option B: use Trivy instead of Grype, which is native but attaches findings to the image, so the SBOM layer would have no findings of its own. Option C: keep Syft plus a small custom Grype module. Decide after the spike; B changes `scope.md` §2 and §3 and needs an ADR.
3. **Semgrep attaches to the repository.** `schema.md` attaches Semgrep findings to the commit. Either change the schema to the repository (simpler, and code flaws are standalone negatives anyway) or add commits ourselves.
4. **L3 (image to service) is observed.** ECS containers point to the ECR image in Cartography's own data, so `RUNS` is less of an inferred edge than `schema.md` assumes. The baseline can read it, but the testbed must still vary it (mutable tags).
5. **L2 (SBOM to image) is the open link.** Syft packages have no digest and no SBOM node. How Cartography chooses the `Image` for a Syft report (as for Trivy, probably through the file name or key) has to be tested.

## 3. To verify in the graph (spike, Sprint 1)

- Properties of `GitHubDependabotAlert` and `AWSInspectorFinding` (CVE, package, version, image digest).
- Whether Inspector findings really attach to `AWSECRImage` and which property holds the digest.
- How Cartography picks the image for a Syft file, and what happens when no image exists.
- Whether the GitHub module creates commit data with `--github-commit-lookback-days`.
- Which credentials the Semgrep module needs, and whether a free account is enough.
- Whether a later sync (with its cleanup) deletes our `SAME_ROOT_CAUSE` edges (`schema.md` §8).
- The label names: the docs use both `ECRImage` and `AWSECRImage`.