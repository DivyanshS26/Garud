# Evaluation plan

Status: DRAFT, for review. Items marked **(decide)** are open decisions, collected in §8. The testbed cut (2 applications, 2 variants) was confirmed by Smit on 2026-12-19.
Depends on: `scope.md` §6, `schema.md` §5 and §6, ADR `0003`.

This plan says how the research questions are answered with numbers. It does not repeat the design of the ground truth or the graph; it points to where they are defined.

---

## 1. Goal, questions, metrics

The plan follows the Goal Question Metric method (ADR `0001`): one goal, questions that say whether the goal is met, and metrics that answer each question.

### Goal

*Analyze the identifier-based baseline and the LLM resolver added on top of it for the purpose of comparing them with respect to the correctness of the links they form between findings that share a root cause, from the viewpoint of a developer who wants to see one root cause instead of separate findings per layer, in the context of a testbed of vulnerable-by-design applications deployed through our CI → ECR → ECS pipeline in several variants.*

### Questions

| Question | From | Asks |
|---|---|---|
| Q1 | SRQ1 | How many of the true links does the baseline find, and how many of its links are true? |
| Q2 | SRQ2 | What share of the links the baseline misses does the LLM recover? |
| Q3 | SRQ2 | Are the links the LLM adds correct? |
| Q4 | RQ | Taken together, does the LLM improve on the baseline? |
| Q5 (secondary) | explains misses | How accurate are the resource-to-resource links (repository → image → service) that the finding links rest on? |

### Sets used in the metric definitions

For one edge type (code → SBOM or code → cloud) and one testbed run (see §3), using only edges whose confidence is at or above the chosen threshold:

- **T**: the true edges from the ground truth. For each root cause, one directed edge from the origin finding to each related finding.
- **B**: the `SAME_ROOT_CAUSE` edges created by the baseline (`method = baseline`).
- **L**: the edges created by the LLM (`method = llm`). The LLM only looks at what the baseline did not link, so **B** and **L** do not overlap.
- **C = B ∪ L**: the combined result.

An edge counts as correct only if it is in **T**: same origin, same related finding, same direction. An edge that involves a negative (a standalone finding or a look-alike, see `schema.md` §6) is a false positive.

### Metrics

| Metric | Answers | Definition |
|---|---|---|
| M1 baseline recall | Q1 | \|B ∩ T\| / \|T\| |
| M2 baseline precision | Q1 | \|B ∩ T\| / \|B\| |
| M3 recovery rate | Q2 | \|L ∩ T\| / \|T \ B\|: of the true links the baseline missed, the share the LLM found |
| M4 precision of LLM-added links | Q3 | \|L ∩ T\| / \|L\| |
| M5 combined recall | Q4 | \|C ∩ T\| / \|T\| |
| M6 combined precision | Q4 | \|C ∩ T\| / \|C\| |
| Improvement | Q4 | M5 − M1 (gain in recall) |

Every metric is reported with its counts (true positives, false positives, false negatives), not only as a ratio, because the testbed is small and a ratio of 3 out of 4 reads differently from 75 out of 100.

Special cases:
- If the baseline finds every true link in a run (\|T \ B\| = 0), M3 is not defined and is reported as "n/a". This is expected for the identifier-rich variant.
- If a method creates no edges (\|B\| = 0 or \|L\| = 0), its precision is not defined and is reported as "n/a" with the counts.

### Secondary metrics (only if time remains, see `scope.md` §7 cut order)

| Metric | Answers | Definition |
|---|---|---|
| Lineage accuracy | Q5 | Recall and precision of the repository → image, SBOM → subject and service → image edges, against the lineage in the ground truth |
| Cost and latency | Q2, Q3 | LLM tokens, cost and time per run and per link created |
| Calibration | Q3 | Precision of the LLM edges in each confidence band (e.g. 0.5–0.7, 0.7–0.9, 0.9–1.0): does a higher confidence mean a higher precision? |

## 2. Ground truth and counting rules

The ground truth is defined in `schema.md` §6 and ADR `0003` and is not repeated here. In short: it is determined by how the testbed is built, never by matching CVE IDs; it includes negatives; it is one JSON file per testbed run in `eval/ground_truth/`; and the resolver code must not reference it (CI check).

Counting rules for the evaluation:

1. **Both findings must exist in the graph.** A true link counts only if both of its findings were reported by the scanners and ingested. If a scanner never reported a seeded finding, that is a scanner miss, not a resolver miss. These cases are counted separately and reported, and they count against neither the baseline nor the LLM.
2. **Edges are selected by `method` and `run_id`** (`schema.md` §1 and §5), so repeated LLM runs are never mixed.
3. **Finding edges whose lineage path used an LLM-made edge** are labelled `llm` (proposed in `schema.md` §8). Metrics M3 and M4 depend on that rule, so it must be confirmed before the final run. **(decide)**
4. **Confidence thresholds.** Every metric is reported for the set of edges with confidence at or above a threshold. The grid is **all edges, 0.5, 0.7 and 0.9** as a starting proposal, to be fixed after the pilot. **(decide)** The confidence rule in `schema.md` §5 (lowest value on the path) applies to all edges, and the baseline's fixed confidence values still have to be defined (`schema.md` §8).

## 3. Testbed and pipeline variants

Full description of the testbed: `scope.md` §6. For the evaluation the unit is a **testbed run**: one application built with one pipeline variant (a new build gives new image digests, so each run has its own ground-truth file).

| Variant | What the pipeline provides | Expected effect |
|---|---|---|
| Identifier-rich | OCI labels (source and revision), provenance, commit-SHA image tags | The baseline finds most links; little left for the LLM |
| Identifier-poor | Tag `latest`, no labels, registry name given through a workflow variable | The baseline misses many links; this is where the LLM can add value |

- **Applications:** 2 vulnerable-by-design applications in different ecosystems (e.g. OWASP Juice Shop and one Python or Java application), with specific vulnerable dependency versions pinned as seeds. **Cut from 3 to 2, confirmed by Smit 2026-12-19.** The two applications themselves are still to be chosen (Sprint 1 and 3).
- **Variants:** 2 (rich and poor). **Cut from 3 to 2, confirmed by Smit 2026-12-19.**
- That gives **4 testbed runs**. Each run includes negatives in roughly the same number as true links: standalone findings (Semgrep code flaws, cloud-originating findings) and look-alikes (the same vulnerable library in the other application).

## 4. Procedure

1. **Build the testbed runs.** Build and deploy each application with each variant. Record the build records.
2. **Generate and review the ground truth.** A script creates one file per run from the build records and the seeded dependencies. It never uses the resolver's matching rules. Then review each file by hand.
3. **Ingest the scanner findings** into the graph and check that every seeded finding is present (counting rule 1).
4. **Run the baseline.** It is deterministic: run it twice and check that the edges are identical, then keep one run.
5. **Pilot run.** Run the LLM on a subset of one application (or one run). Use it to:
   - fix the prompt, model and settings,
   - fix the confidence thresholds,
   - fix the **precision floor** (see below).
6. **Freeze.** After the pilot, the prompt version, model, settings, thresholds and floor are written down and **not changed**. If any of them changes, the final runs are repeated. The pilot data are not part of the reported results, so they come from a subset that is excluded from the final run or from a separate extra run. **(decide which)**
7. **Final runs.** Run the LLM on all 4 runs, **N times each** (proposal: N = 3; fix after the pilot from its cost) because LLM output varies. Every repeat has its own `run_id`.
8. **Compute the metrics** for every `run_id`, then summarise the repeats (mean, minimum and maximum).
9. **Error analysis.** List the links the LLM recovered and the false positives it created, with the evidence it gave, and group the failures by cause.

### How the precision floor is set

The floor cannot be known before the pilot, and it must not be tuned on the final numbers. The rule is that it is fixed after the pilot and before the final runs, and then not changed. **Proposal: set it to the baseline's own precision (M2) on the pilot subset**, so the LLM's additions must be at least as reliable as the baseline's links. The alternative is a fixed value such as 0.9, agreed with the supervisor. **(decide)** In both cases the precision of LLM-added links is also reported across the confidence thresholds, so the reader can see the trade-off and is not dependent on one number.

## 5. Answering the questions

- **SRQ1:** M1 and M2 over all 4 runs, per edge type and per variant.
- **SRQ2:** M3 and M4, per variant and across confidence thresholds, with the list of recovered links and false positives from the error analysis.
- **RQ:** the LLM **improves** on the baseline if M5 is higher than M1 and M4 is at or above the precision floor. Report it per variant and overall; improvement in the identifier-poor variant only is a valid and expected result.
- **"No improvement" is a valid result**, and so is "improvement with a precision below the floor" (reported as a trade-off, not as a success).

The results are indicative, not statistically conclusive: the testbed is small. No significance tests are claimed; the counts, the spread over the repeats and the error analysis carry the argument.

## 6. Reporting

- One table per edge type with columns for the identifier-rich and identifier-poor variants and rows for M1 to M6, each with counts.
- A table of M4 and M5 across the confidence thresholds.
- The list of LLM-recovered links and LLM false positives with their evidence.
- The secondary metrics, if they were measured.
- The scanner misses (counting rule 1), so that the reader knows how many seeded findings never entered the graph.
- Everything needed to repeat the evaluation (testbed scripts, ground-truth files, prompt version, model, `run_id`s) is published with the code for reproducibility, but this is not described as a standard benchmark (`scope.md` §6).

## 7. Threats to validity (starting list)

Feeds the Threats to Validity section of the thesis (chapter 2) and the limitations in `scope.md` §7.

| Threat | Kind | Mitigation |
|---|---|---|
| The testbed pipelines are built by us and may be cleaner or messier than real ones | External | Two variants from rich to poor; one small real-world check verified by hand if time allows |
| The baseline is our own implementation; a weak baseline would flatter the LLM | Construct | Implement it with every identifier we know, document its rules, review them before the pilot |
| Small number of apps and runs (2 applications, 2 variants, 4 runs) | Statistical | Report counts and spread; claim indicative results only |
| LLM output varies between runs | Reliability | N repeats per run, report the spread |
| The prompt is tuned on the pilot and could be over-fitted to it | Internal | Freeze after the pilot, keep pilot data out of the final results |
| Errors in the ground truth | Internal | Generate from the build records, review by hand, never derive from CVE matching |
| The LLM may know the popular vulnerable applications and their CVEs from its training data | Construct | The LLM only sees finding and resource metadata, not the application source; note it as a limitation |
| Dependabot alerts describe the default branch, not a specific commit | Internal | Build images from the default-branch head (`scope.md` §7) |
| Results are confined to AWS | External | State it as a limitation (ADR `0005`) |
| Scanner versions and vulnerability data change over time | Reliability | Record scanner versions and the date of each ingestion |

## 8. Open decisions

1. ~~Confirm the proposed cuts: 2 applications and 2 pipeline variants.~~ **Confirmed by Smit 2026-12-19.**
2. Precision floor: the baseline's precision on the pilot, or a fixed value.
3. Number of LLM repeats per run (N = 3 proposed), after the pilot cost is known.
4. Confidence threshold grid (all, 0.5, 0.7, 0.9 proposed).
5. Where the pilot data come from, so that they stay out of the final numbers.
6. Label of a finding edge whose lineage path includes an LLM-made edge (proposed `llm`, `schema.md` §8).
7. Baseline confidence values per rule type (`schema.md` §8).

Six decisions remain open (2 to 7).