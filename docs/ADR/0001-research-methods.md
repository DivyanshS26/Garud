# 0001. Use Design Science, AI Model Benchmarking and Goal Question Metric

Status: Proposed
Date: 2026-11-30

## Context

- The research question is comparative: can an LLM improve on identifier-based matching to correctly link related security findings across source code, SBOM and deployed cloud resources?
- We build an artifact: a graph-based solution containing the identifier-based baseline and an LLM resolver that links the findings the baseline misses.
- We build a testbed with a known ground truth, so that both resolvers can be measured on the same data and runs.
- The study has no human participants, so user-study methods do not apply.

## Options considered

1. **Design Science + AI Model Benchmarking + Goal Question Metric (GQM).**
   - Pros: covers building the artifact and evaluating it; the metrics follow directly from the RQ and SRQs; the baseline and the LLM are compared like for like on one testbed.
   - Cons: the testbed is a large effort, and a small testbed gives indicative results rather than statistically conclusive ones.
2. **Controlled Experiment in Software Engineering** (as the evaluation method, in place of benchmarking).
   - Pros: formal hypothesis testing with statistics.
   - Cons: this method is built around human participants and statistical power, and we have neither: there are no participants and the testbed is small. It also does not cover building the artifact, which is what Design Science covers.

## Decision

We use Design Science, AI Model Benchmarking and Goal Question Metric, in this sequence:

1. **GQM** defines the metrics from the RQ and SRQs.
2. **Design Science** builds the artifact (the graph model, the baseline and the LLM resolver) and evaluates it.
3. **AI Model Benchmarking** runs both the baseline and the LLM resolver on the same testbed with the same ground truth and compares them on the metrics defined with GQM.

We do not take Controlled Experiment because it is aimed at human participants and statistical hypothesis testing, which this study cannot support, and because it does not cover building the artifact.

Threats to Validity is included as a required section of the thesis (initial content in `scope.md` §7).

## Consequences

- Good: the metrics follow directly from the RQ and SRQs, and the comparison between baseline and LLM is like for like.
- Good: "no improvement" is a valid result, so the design does not depend on the LLM winning.
- Hard: the testbed is the main effort (Sprint 3). Building it and its pipeline variants involves trial and error.
- Hard: results are indicative, not statistically conclusive, because the testbed is small.
- Hard: LLM output varies between runs, so runs are repeated and the variation reported.
- To do: confirm the methods with the professor.
- To do: fix the metrics (including the precision floor) before the final evaluation run.
