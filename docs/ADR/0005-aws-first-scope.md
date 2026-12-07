# 0005. Use AWS as the only cloud

Status: Proposed
Date: 2026-12-07

## Context

- The thesis links findings across source code, SBOM and deployed cloud resources. The deployed layer needs one cloud where we can build a real path from repository to image to running service, because that path is what the links are checked against.
- Time and budget allow only one cloud (one student, limited time, a testbed that costs money to run).
- Cartography (ADR 0002) has to support the cloud, so we do not write the ingestion for it from scratch.

## Options considered

1. **AWS.** Cartography has an AWS module, and its documentation lists the services we need (ECR, ECS, Inspector). The identifiers we rely on for the links (image digest, ARN) exist in ECR and ECS.
2. **Azure or GCP.** Cartography supports both, so this is not a Cartography limitation. We rejected them because they need a second set of modules and a different scanner and registry setup, and we do not have the time.
3. **Several clouds.** Would multiply the testbed and ingestion work, and would not change the research question.

## Decision

We use AWS as the only cloud provider.

- The cloud layer is scanned with **AWS Inspector**, which gives findings on container images (package vulnerabilities only, to be confirmed in Sprint 1).
- We build a CI pipeline that pushes images to **ECR** and runs them on **ECS**, so the testbed has a real repository to image to service path.
- Azure and GCP are out of scope (see `scope.md` §5).
- ECS is chosen over EKS because it is simpler to set up for a testbed.

## Consequences

- Good: Cartography has modules for the AWS services we use, so ingestion is easier to build. The pipeline is simple and the identifiers we need exist.
- Hard: the results are confined to AWS. The links rely on AWS identifiers, and we cannot say how the approach behaves on other clouds. This goes into the Threats to Validity section.
- Hard: the testbed has a cost. We set a budget and tear the environment down when it is not in use.
- To verify in Sprint 1: which Cartography modules and node types cover ECR, ECS and Inspector (see `schema.md` §8).
