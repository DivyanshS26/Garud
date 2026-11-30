# 0003. Evaluate against a seeded testbed with an external ground truth

Status: Proposed
Date: 2026-11-30

## Context

- The research question can only be answered by comparing the links a resolver predicts with the true links, so an answer key (ground truth) is needed.
- Real environments have no answer key: nobody knows which findings share a root cause.
- The baseline matches on CVE ID and package name. An answer key built the same way would let the baseline score trivially.
- The LLM must not be able to see the answer key.
- We build a testbed and vary how many identifiers are available in its pipelines, from identifier-rich (labels, commit SHA tags) to identifier-poor (`latest` tags, no labels). The baseline is implemented fairly, and its misses are measured, not planted.

## Options considered

**Real-world data.** Pro: realistic. Con: hard to judge, because the true links are unknown and labelling them by hand is slow and subjective.

## Decision

We create a testbed and seed it with known origins (vulnerable dependencies). The true links are known by construction, because we build and deploy the applications.

- The ground truth includes **negatives**: standalone findings and look-alikes (for example the same CVE in a different application).
- It lives **outside the graph**, as one JSON file per testbed run, and is generated from the testbed's build records and then reviewed by hand. It is never produced by matching CVE IDs.
- The resolver code must not reference it; a CI check enforces this.
- **Both the baseline and the LLM** are measured against it on the same testbed, because SRQ1 asks how well the baseline does on its own and SRQ2 asks whether the LLM improves on it.

Details are in `scope.md` §6 and `schema.md` §6.

## Consequences

- Good: we can judge the performance of the two systems fairly.
- Good: the LLM cannot see the answer key.
- Hard: creating a testbed that is rich in information and can test both systems is difficult, and it is the main effort of Sprint 3.
- Hard: results from a self-built testbed may not generalise to messy real pipelines. Mitigation: vary the pipeline variants, and add one small real-world check verified by hand if time allows.
- To do: write the JSON Schema for the ground-truth file (Sprint 3), decide how look-alike negatives are chosen, and add the CI leakage check.
