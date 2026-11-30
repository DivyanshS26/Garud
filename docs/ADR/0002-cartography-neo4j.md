# 0002. Use Cartography with Neo4j as the graph store

Status: Proposed
Date: 2026-11-30

## Context

- The research asks whether an LLM can improve on identifier-based matching to link related security findings across source code, SBOM and deployed cloud resources.
- The solution needs a graph in which resources and findings are nodes. The links between them (lineage between resources, attachment of findings to resources, and root-cause links between findings) are edges.
- Deciding whether a link exists means following paths across the layers (for example repository, image, SBOM, component), which is what a graph supports naturally.
- Data has to be ingested from GitHub and AWS, which is a lot of work to write from scratch.
- This is one student with limited time. The effort belongs in the resolver, not in building a graph platform.

## Options considered

1. **Build the graph layer from scratch.** Full control, but it is time-consuming and is not the focus of the research.
2. **A relational database (RDBMS).** Familiar and simple to run. When the relations are many and the links between them complex, queries across layers are harder to write and read than in a graph.
3. **Cartography with Neo4j.** Cartography provides connectors that ingest infrastructure from many tools into a graph, and Neo4j stores nodes and edges and supports traversal.

## Decision

We use Cartography with Neo4j.

- **Cartography** is the data part. It provides connectors for tools such as GitHub and AWS and ingests the infrastructure and its relationships into the graph. Findings from our four scanners (Dependabot, Semgrep, Grype, Inspector) may need custom ingestion modules; which ones is confirmed in Sprint 1.
- **Neo4j** is the graph database. It stores nodes and edges, so we can build the relationships between findings and resources and traverse the lineage. The traversal gives the resolver its evidence; the resolver then creates the root-cause links.
- To our knowledge Cartography stores its data in Neo4j, so this is one coupled decision.

We chose it over the alternatives because it saves the time of building ingestion and a graph layer, and because path queries across layers fit a graph better than a relational database.

## Consequences

- Good: Cartography provides many connectors, so the ingestion is easier to build.
- Hard: we depend on Cartography's data model and release cycle. If a connector we need is not available, we have to write custom ones, possibly many.
- To verify in Sprint 1: which Cartography modules exist for GitHub, ECR, ECS, Syft, Semgrep, Dependabot and Inspector, and what each provides (see `schema.md` §8).
- To verify in Sprint 1: Cartography's sync removes data it no longer sees. Our predicted edges and run history must survive it (the "never overwritten" rule in `schema.md` §1).
