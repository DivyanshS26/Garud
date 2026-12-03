# 0004. Use Python for the project's own code

Status: Proposed
Date: 2026-12-03

## Context

- The thesis needs custom code to ingest scanner findings, resolve links between them, and evaluate the results.
- Cartography (ADR 0002) is a Python project. Neo4j has drivers for several languages, and the LLM is called through an API with SDKs in several languages.
- Time is limited (about 15 hours a week). The author is most fluent in Java and less so in Python.

## Options considered

1. **Python for everything.** Cartography is Python, so custom ingestion modules must be Python. Using it for the resolver and evaluation too keeps the whole pipeline in one language.
2. **Java for the resolver and evaluation, Python for ingestion.** Java is the author's strongest language. The ingestion part would still have to be Python, because custom modules plug into Cartography. This gives two languages and glue code between them.
3. **TypeScript for the resolver and evaluation, Python for ingestion.** Same split as Java. LLM SDK support is somewhat better in TypeScript than in Java, but it is still two languages, and TypeScript is not a strength of the author either.

## Decision

We use Python for all of the project's own code: `ingest/`, `resolve/` and `eval/`.

- Cartography is written in Python, so the custom ingestion modules have to be Python too. This is the deciding reason.
- Neo4j and the Anthropic SDK are both well supported in Python.
- This decision covers our own code only. The testbed applications (third-party, in their own languages) and the infrastructure tooling for the CI to ECR to ECS pipeline are outside it.

## Consequences

- Good: one language across the whole pipeline, so the modules fit together better and no glue code between languages is needed.
- Hard: Python has a learning curve for the author. We counter it with test cases written early, in a test-driven style, and with the type checker, `ruff` and `pytest` in the Sprint 0 CI skeleton.
- Performance is not a concern at the scale of the testbed.
