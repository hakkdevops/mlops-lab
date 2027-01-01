# Warranty AI MLOps Platform Lab

This is the practical lab guide for building an AWS-based warranty AI platform
for learning platform-engineering and MLOps practices.

Continue from the existing repository configuration rather than creating a
second Terraform project or replacing state. Before starting or resuming a
stage, verify the intended AWS account, inspect the working tree, and run
read-only checks. Terraform configuration does not prove that live AWS state
matches it.

## How to use this guide

The guide is a stable sequence, not a live status dashboard. Use the following
markers while working:

| Marker | Meaning |
| --- | --- |
| `[VERIFY]` | Run read-only checks before continuing. |
| `[BUILD]` | Implement and test this stage. |
| `[BLOCKED]` | A decision, dependency, quota, or approval is required. |
| `[OPTIONAL]` | Useful extension, but not required for the core demonstration. |

Configuration in Terraform does not prove that AWS currently matches it.
When the guide says "verify," use the AWS account, `terraform plan`, and
resource-specific read commands to establish current evidence.

Do not paste Terraform state, saved plans, credentials, account secrets, token
values, private warranty data, or environment files into Git or the guide.

## Job-role coverage

This lab is organized around the major responsibilities in the role:

1. AWS platform engineering and Infrastructure as Code.
2. Python data ingestion, transformation, quality, and lineage.
3. CI/CD for applications, infrastructure, models, and LLM workflows.
4. Docker, ECR, and eventually EKS workload delivery.
5. ML experiment tracking, model registry, deployment, evaluation, and rollback.
6. Bedrock-style prompt and LLM evaluation workflows.
7. CloudWatch, Prometheus/Grafana, logging, alerts, and runbooks.
8. IAM, OIDC, encryption, Secrets Manager, network security, and compliance.
9. Availability, performance, reliability, and cost control.

The domain scenario is a simplified warranty workflow:

```text
Warranty/service records
        |
        v
S3 raw/
        |
        v
Validation + PII checks
        |
        +--> invalid --> quarantine/
        |
        v
Clean and transform --> curated/
        |
        v
Feature/data preparation
        |
        v
ML or LLM evaluation
        |
        +--> ML claim classifier
        `--> LLM service-summary assistant
        |
        v
Containerized API + monitoring
```

Use synthetic warranty data only. Do not use real customer, employee, VIN, or
claimant data in this learning project.

## 0. [VERIFY] Resume safely

The stages below can be completed in order, but do not mark them complete from
the guide alone. Record evidence in a pull request, test report, CI artifact, or
controlled run record. Keep dated observations outside the durable lab plan
when they describe a particular deployment.

Use the repository links to locate the relevant configuration:

| Area | Source |
| --- | --- |
| Development Terraform root | [Development Terraform](../infra/environments/dev/) |
| Backend state | [backend.tf](../infra/environments/dev/backend.tf) |
| Network and provider | [main.tf](../infra/environments/dev/main.tf) |
| S3, KMS, and lifecycle | [storage.tf](../infra/environments/dev/storage.tf) |
| ECR | [ecr.tf](../infra/environments/dev/ecr.tf) |
| CloudWatch Logs | [logs.tf](../infra/environments/dev/logs.tf) |
| Workload IAM | [iam.tf](../infra/environments/dev/iam.tf) |
| GitHub OIDC provider | [github-oidc.tf](../infra/environments/dev/github-oidc.tf) |
| IAM design and verification | [IAM access matrix](foundation/iam-access.md) |

The provider lock file records dependency selections; it is not an AWS
resource and is never "applied." An OIDC provider alone does not grant GitHub
Actions deployment access.

### Read-only resume checks

Open PowerShell in the repository root and run:

```powershell
cd C:\Users\hakki\projectl\intelligentSoftwarefactory\mlops
git status --short
aws sts get-caller-identity --no-cli-pager
cd infra\environments\dev
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Expected resume decision:

1. Confirm that the AWS account is the intended development account.
2. Confirm that the backend is still `mlops-warranty-terraform-state`.
3. Review the plan. Stop if it proposes unexpected deletion, replacement,
   KMS destruction, state movement, or an unrelated account.
4. Do not run `terraform apply` merely because this guide says "configured."

After verification, choose the first stage whose implementation or completion
evidence is incomplete.

## 1. [VERIFY] Preserve the AWS foundation

### 1.1 Confirm account, region, and backend

```powershell
aws sts get-caller-identity --no-cli-pager
aws configure list
aws s3api get-bucket-location --bucket mlops-warranty-terraform-state
```

Check:

- The account ID is the intended non-production account.
- The active identity is temporary/federated where possible.
- The backend bucket region is `ap-south-1`.
- No credentials are written into Terraform files or Git.

### 1.2 Verify the state bucket

```powershell
aws s3api get-bucket-versioning `
  --bucket mlops-warranty-terraform-state `
  --output json

aws s3api get-public-access-block `
  --bucket mlops-warranty-terraform-state

aws s3api get-bucket-encryption `
  --bucket mlops-warranty-terraform-state
```

Record only sanitized status evidence. Do not commit state.

### 1.3 Verify the managed foundation

From `infra\environments\dev`:

```powershell
terraform state list
terraform plan
```

Use `terraform state list` to see what this Terraform configuration tracks.
A plan showing no changes means current configuration and refreshed AWS state
agree at that moment; it does not test application functionality.

Completion evidence:

- [x] Intended account recorded internally.
- [x] State bucket checks completed.
- [x] Plan reviewed and saved as evidence outside Git, if required.
- [x] Unexpected plan actions resolved.

## 2. [BUILD] Finish secure GitHub Actions access

Goal: let GitHub Actions obtain short-lived AWS credentials through OIDC.
Never store long-lived AWS access keys in GitHub.

Before adding more access, verify whether the GitHub OIDC provider already
exists in AWS and is managed by Terraform. If it exists, reuse or import it
rather than creating a duplicate. The OIDC provider alone does not grant
deployment access. The GitHub Actions design requires:

1. The exact GitHub repository owner/name.
2. Separate plan and apply IAM roles, so a pull request cannot deploy changes.
3. Trust policies restricted by `aud`, `sub`, repository, branch, or
   protected environment.
4. Separate least-privilege plan and apply permissions.
5. GitHub workflows for pull-request validation and protected deployment.
6. Protected-environment approval for apply.

### 2.1 Required design decisions

Record these before writing the role:

```text
GitHub owner/repository: hakkdevops/mlops-lab
Deployment branch: main
GitHub protected environment: dev
AWS account ID: verified at deployment time; not stored in Git
Resources the plan role may read:
Resources the apply role may manage:
Who approves production-like changes:
```

### 2.2 Trust policy target

The workflow must receive these token claims:

```text
aud = sts.amazonaws.com
sub = repo:OWNER/REPOSITORY:environment:ENVIRONMENT
```

The example above is the default name-based prefix. Before writing the trust
policy, inspect the repository's live setting:

```powershell
gh api repos/OWNER/REPOSITORY/actions/oidc/customization/sub
```

If `use_immutable_subject` is `true`, GitHub replaces the owner and repository
names with stable numeric IDs. For this repository, the configured prefix is
`repo:hakkdevops@183829746/mlops-lab@1519569301`, producing these exact plan and
apply subjects:

```text
repo:hakkdevops@183829746/mlops-lab@1519569301:pull_request
repo:hakkdevops@183829746/mlops-lab@1519569301:environment:dev
```

Use the exact emitted prefix in AWS. A repository rename can otherwise change
the name-based subject, while immutable IDs preserve the identity across
renames.

Use an environment subject for deployment approval when the repository
supports GitHub environments. Do not use a wildcard `sub` in a shared or
production-like account.

### 2.3 Role and pipeline separation

Use the two roles for different levels of access:

- The plan role may read configuration and state needed to create a plan, but
  cannot create, change, or delete infrastructure.
- The apply role receives narrowly scoped deployment permissions. Its workflow
  uses the protected `dev` environment and cannot run without the required
  approval.

An OIDC provider only enables token verification; the role trust policy and
permissions policy determine whether a GitHub workflow can assume a role and
what that role may do.

### 2.4 Pipeline phases

Start with a pull-request workflow:

```text
checkout
detect infrastructure changes
terraform fmt -check
terraform init
terraform validate
terraform plan
upload sanitized plan summary
```

Documentation-only pull requests use a separate workflow that validates
Markdown files and local links without AWS credentials. Because branch
protection requires the existing Terraform check name, that workflow also
performs the documentation-only path when no infrastructure files changed.
Terraform setup, OIDC authentication, initialization, validation, and planning
are skipped for that path.

Do not automatically apply pull requests. An apply workflow should:

```text
checkout
assume AWS role through OIDC
terraform init
terraform plan
manual environment approval
terraform apply reviewed-plan
```

Completion evidence:

- [x] Repository and environment values decided.
- [x] Separate plan and apply roles designed and reviewed.
- [x] Trust policy limited to the exact repository and environment/branch.
- [x] Pull requests run format, validation, and plan checks.
- [x] Apply requires review.
- [x] A failed authentication attempt does not reveal secrets.

## 3. [BUILD] Define the warranty data contract

Follow the
[Stage 3 learner/agent exercise](stage-3-data-contract-exercise.md) for the
step-by-step implementation, checkpoints, commands, and completion evidence.

Start with synthetic JSON or CSV records. Every record should demonstrate
where data quality and governance controls apply.

Suggested fields:

```text
claim_id
vehicle_model
model_year
claim_date
fault_category
description
labor_hours
resolution
```

Rules:

- Do not store real VINs, customer names, addresses, phone numbers, or claim
  details.
- Write the source object to `raw/`.
- Write validated data to `curated/`.
- Write invalid records and a reason code to `quarantine/`.
- Preserve source object name, schema version, ingestion timestamp, and
  checksum for lineage.
- Never place raw and curated data in Terraform state or logs.

Create this structure later:

```text
src/
  ingestion/
  validation/
  features/
tests/
  fixtures/
  test_ingestion.py
  test_validation.py
```

Completion evidence:

- [ ] Schema is versioned.
- [ ] Validation rules are tested.
- [ ] At least one valid, invalid, and duplicate record is included.
- [ ] Every output has lineage metadata.

## 4. [BUILD] Build the first Python ingestion pipeline

Start locally; do not add AWS permissions until the local tests pass.

Minimum Python components:

```python
def validate_record(record: dict) -> tuple[bool, list[str]]:
    ...

def transform_record(record: dict) -> dict:
    ...
```

Pipeline behavior:

```text
read record
  -> validate
  -> add lineage
  -> transform
  -> valid? write curated
  -> invalid? write quarantine with reasons
```

Use:

- Python and `pytest` for unit tests.
- `boto3` only at the AWS boundary.
- `structlog` or standard structured JSON logging.
- Pydantic when strict schema validation becomes useful.
- Parquet in `curated/` when the dataset grows.
- SQL/Athena later for analytical access, not for the first unit test.

Do not print the full record in logs. A warranty description may contain
sensitive information even in a synthetic-looking source.

Suggested test commands:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pytest
```

Completion evidence:

- [ ] Missing fields are rejected.
- [ ] Invalid dates and numbers are rejected.
- [ ] Valid records transform deterministically.
- [ ] Tests do not require AWS or network access.
- [ ] Logs contain identifiers and reason codes, not sensitive payloads.

## 5. [BUILD] Deploy an event-driven ingestion workload

Use the existing ingestion IAM role after the workload's required actions are
fully known. Add only permissions that the implementation actually uses.

Suggested first topology:

```text
S3 raw/ event
  -> EventBridge or SQS
  -> Lambda ingestion function
  -> S3 curated/ or quarantine/
  -> CloudWatch logs and alarms
  -> dead-letter queue for repeated failures
```

Important requirements:

- Package Lambda code deterministically.
- Pin Python dependencies.
- Use S3 event filtering deliberately to avoid loops.
- Set timeout, memory, concurrency, and retry behavior from measurements.
- Use an SQS dead-letter queue for failed asynchronous work when added to the
  architecture.
- Update the IAM role only with S3/SQS/CloudWatch actions required by the final
  topology.
- Avoid accidentally triggering ingestion on `curated/` or `quarantine/`.

Completion evidence:

- [ ] Valid object reaches `curated/`.
- [ ] Invalid object reaches `quarantine/`.
- [ ] Duplicate processing is idempotent.
- [ ] Repeated failure reaches the dead-letter path.
- [ ] CloudWatch query can locate the processing result.
- [ ] Positive and negative IAM tests are recorded.

## 6. [BUILD] Add data quality, lineage, and governance

Implement quality dimensions:

- Completeness: required fields exist.
- Validity: dates, categories, and numeric ranges are valid.
- Uniqueness: duplicate claim IDs are detected.
- Timeliness: late-arriving data is measured.
- Consistency: related fields agree.

Produce a run manifest for each processed input:

```json
{
  "source_object": "raw/example.json",
  "source_checksum": "...",
  "schema_version": "1",
  "pipeline_version": "...",
  "record_counts": {
    "read": 0,
    "curated": 0,
    "quarantined": 0
  }
}
```

Use synthetic placeholders in documentation. Store manifests in a controlled
metadata location, not in Terraform state.

Completion evidence:

- [ ] A rejected object is traceable to its source.
- [ ] Quality metrics can be queried or viewed.
- [ ] Schema changes require review.
- [ ] PII/secrets are excluded from logs.

## 7. [BUILD] Experiment tracking and model registry

Train a small baseline warranty classifier only on synthetic or public data.
The objective is learning the lifecycle, not producing a production model.

Start with:

- Baseline: rule-based or simple text classifier.
- Candidate: scikit-learn pipeline.
- Training script with deterministic random seed.
- Train/validation/test split.
- MLflow experiment tracking initially.
- Model metrics, parameters, dataset version, and code version.

Track:

```text
model name
model version
training dataset version
feature schema
hyperparameters
evaluation metrics
owner
approval state
```

Do not register a model merely because it has higher average accuracy. Review:

- Recall for safety- or fraud-relevant classes.
- Class imbalance.
- Bias across useful non-sensitive groups.
- Latency and memory.
- Failure behavior when fields are missing.

Later, map the same lifecycle to **SageMaker training, pipelines, Model
Registry, endpoints, and monitoring** after confirming regional availability,
quotas, instance cost, and IAM scope.

Completion evidence:

- [ ] Baseline and candidate use the same evaluation set.
- [ ] Runs have reproducible metadata.
- [ ] A registry version includes approval metadata.
- [ ] A rejected model cannot be silently deployed.

## 8. [BUILD] Package and deploy a model API

Build a small Python API:

```text
POST /predict
GET /health/live
GET /health/ready
GET /metrics
```

Container requirements:

- Run as a non-root user.
- Use a pinned, minimal Python base image.
- Add a health check.
- Keep model files/version references outside the image when update cadence
  requires it.
- Scan the image before release.
- Tag images immutably.
- Store the image in the existing ECR repository.

Use a local Kind or Docker test first. Container execution order:

```text
unit tests
container build
image scan
container integration test
ECR push
deployment to test
smoke test
```

EKS comes after the API, image, IAM, and network requirements are stable.
Before adding EKS, estimate node, load balancer, control-plane, NAT, logging,
and storage costs.

### 8.1 [BUILD] Short-lived EKS demonstration

Treat EKS as a **time-bounded portfolio exercise**, not a continuously running
development environment. The EKS cluster and worker capacity must have an
explicit start, evidence, and teardown window.

#### Preconditions

Do not create EKS until all of these are complete:

- The containerized API passes local unit and container integration tests.
- A scanned, immutable image exists in ECR.
- The application does not need a public endpoint for its default demo.
- Cluster, node, workload, and deployment permissions are documented.
- The private-subnet egress design is reviewed. Check the VPC configuration and
  live state to determine whether NAT or endpoints exist; if NAT remains
  disabled, decide which VPC endpoints or temporary egress path are required.
- AWS Budget alerts are verified.
- EKS control-plane, worker-node, load-balancer, endpoint, NAT, storage, and
  logging costs have been estimated for the demonstration window.
- A `terraform plan` has been reviewed and explicitly approved. Planning this
  lab is not authorization to provision AWS resources.

#### Terraform and network implementation

Add EKS only to the development Terraform root in Project 3. Reuse the existing
VPC and private subnets:

- One EKS cluster in `ap-south-1`.
- A private API endpoint for normal operation.
- A small EC2 managed node group in private subnets across multiple
  Availability Zones.
- Separate cluster and node IAM roles.
- No broad administrator policy for workload containers.
- Cluster logging selected deliberately, with retention and cost considered.
- No public load balancer unless the demonstration explicitly needs it and
  the access restrictions are documented.

If GitHub Actions cannot reach a private EKS API endpoint, use the planned
private CodeBuild/VPC deployment path. Do not make the Kubernetes API public
simply to avoid configuring this path.

#### Kubernetes workload

Create a Kubernetes namespace, ServiceAccount, Deployment, and Service for the
API. Configure:

- The immutable ECR image digest or revision-bound tag.
- CPU and memory requests and limits.
- Liveness and readiness probes backed by real endpoints.
- A replica count suitable for the short demo.
- Structured application configuration in a ConfigMap.
- EKS Pod Identity or IRSA for AWS access.
- No AWS access keys, secret values, or model credentials in manifests.

Use EKS access entries or the selected authentication mechanism to grant the
deployment identity only the required Kubernetes permissions.

#### Helm decision

Start with plain Kubernetes manifests if the demo requires only one
application. Introduce Helm when environment-specific values or repeatable
upgrade and rollback become necessary:

```text
charts/warranty-api/
  Chart.yaml
  values.yaml
  values-dev.yaml
  templates/
    deployment.yaml
    service.yaml
    serviceaccount.yaml
```

Do not deploy both a hand-written set and a Helm-managed set for the same
resources.

#### Deploy and verify

After explicit approval and a reviewed plan, provision the cluster, then push
the approved API image and deploy the workload:

```powershell
kubectl config current-context
kubectl auth can-i get pods -n warranty-ai
kubectl apply -f <approved-manifests>
kubectl rollout status deployment/warranty-api -n warranty-ai
kubectl get pods -n warranty-ai
kubectl get services -n warranty-ai
```

If Helm is selected:

```powershell
helm lint charts/warranty-api
helm template warranty-api charts/warranty-api -f charts/warranty-api/values-dev.yaml
helm upgrade --install warranty-api charts/warranty-api `
  -f charts/warranty-api/values-dev.yaml
```

Verify only over an approved private or controlled access path:

- `/health/live` succeeds.
- `/health/ready` succeeds.
- One representative synthetic request succeeds.
- `kubectl rollout status` completes.
- A failed readiness probe prevents the release from being promoted.
- Logs can be traced by source revision, image digest, and run ID.
- The workload identity can access only its intended S3 and secret resources.

#### Evidence to preserve

Record sanitized evidence outside Git:

- AWS account and region.
- EKS cluster, Terraform, and application start times.
- Image digest and source revision.
- Reviewed plan summary.
- `kubectl rollout status`, pod state, and health-check results.
- A successful negative IAM/workload-identity test.
- A controlled rollout failure and rollback, if performed.
- Approximate runtime and cost observed before teardown.
- Cluster and node teardown verification.

Do not preserve credentials, private object contents, raw plans, Kubernetes
secret values, or unredacted account resource IDs in the portfolio.

#### Rollback and teardown

For an application failure, restore the previous known-good image and
configuration, then repeat the health and rollout checks. If the cluster or
network setup is faulty, stop the demonstration rather than expanding access.

After the demonstration evidence is captured:

1. Confirm the exact account, Terraform root, and workspace.
2. Run `terraform plan -destroy` and review every proposed deletion.
3. Verify that the plan removes EKS, managed nodes, temporary load balancers,
   and EKS-specific networking only.
4. Obtain explicit approval for destruction.
5. Destroy the approved EKS-specific resources.
6. Verify that no control plane, nodes, load balancer, or temporary endpoint
   remains.
7. Review costs after deletion and record the observed demonstration runtime.

Preserve the remote Terraform backend, backend access, source repository,
reviewed configuration, sanitized evidence, KMS keys needed by retained data,
and application data required by the portfolio. The demo should not depend on
leaving EKS running.

Completion evidence:

- [ ] A reviewed cost estimate and explicit provisioning approval exist.
- [ ] The cluster is private and time-bounded.
- [ ] The API deployment is healthy and traceable to an immutable image.
- [ ] Readiness blocks a bad release and rollback is rehearsed or documented.
- [ ] Workload AWS access is least-privileged and uses workload identity.
- [ ] EKS and cost-bearing temporary capacity are verified deleted.

## 9. [BUILD] Add model monitoring and rollback

Model monitoring should answer different questions from infrastructure
monitoring.

### Infrastructure monitoring

- CPU and memory.
- Request rate, error rate, and latency.
- Pod/node health.
- Restart and saturation.
- Lambda duration, throttles, and dead-letter volume.

### Data and model monitoring

- Missing or unexpected features.
- Distribution drift.
- Class distribution drift.
- Prediction confidence.
- Accuracy when delayed labels arrive.
- Prompt/response quality for LLM features.

Define alerts with owners and actions:

```text
Alert: p95 model latency > threshold
Owner: application/model platform team
Runbook: link to diagnosis steps
Rollback: deploy previous approved model version
Escalation: link to incident channel
```

Rollback is not just changing a container tag. Record:

- Which model version was active.
- Which prompt/system configuration was active.
- Which feature schema and preprocessing version were active.
- Whether the API container also changed.
- How rollback evidence is verified.

Completion evidence:

- [ ] Dashboard separates infrastructure and model health.
- [ ] At least one warning triggers in a controlled test.
- [ ] Rollback is rehearsed and has a time limit.
- [ ] The runbook explains when not to roll back.

## 10. [BUILD] LLMOps for warranty assistance

Start with a synthetic service-note summarization or claim-classification task.
Use Amazon Bedrock only after checking Mumbai model availability, quotas,
security requirements, and cost.

Keep prompts versioned:

```text
prompt ID
prompt version
system instruction
input template
model/provider
temperature and other generation parameters
allowed tools or context
```

Evaluation set examples:

- Correct summary of fault and repair.
- No invented part, date, warranty status, or customer claim.
- Redaction of sensitive information.
- Safe response when source context is missing.
- Resistance to prompt injection in retrieved text.
- Consistent classification.

Useful measures:

- Task-specific pass rate.
- Groundedness.
- Hallucination rate.
- Refusal/abstention quality.
- Cost per accepted response.
- p50/p95 latency.
- Human review agreement.

Do not use model output as the only security control. Validate schema, scope,
authorization, and tool permissions separately.

Completion evidence:

- [ ] Prompt and model settings are versioned.
- [ ] Evaluation has deterministic and human-reviewed cases.
- [ ] Missing-context behavior is tested.
- [ ] A threshold blocks promotion.
- [ ] Rollback changes to an earlier approved prompt/model bundle.

## 11. [BUILD] CI/CD pipeline stages

Use a staged pipeline rather than one large deploy job.

### Application pull request

```text
lint Python
type checks
unit tests
dependency audit
build container
scan container
integration test
```

### Terraform pull request

```text
terraform fmt -check
terraform validate
policy checks
terraform plan
sanitized plan summary
```

### Release

```text
approved artifact
short-lived OIDC credentials
deploy to test
smoke and contract tests
manual approval for higher environment
deploy
monitor
rollback if SLO or smoke test fails
```

Do not rebuild the same application artifact differently for each environment.
Build once, verify the checksum/digest, and promote configuration and the
artifact through environments.

## 12. [BUILD] Security, IAM, and compliance

Security checkpoints:

- Least privilege for each human and workload identity.
- No long-lived AWS keys in GitHub.
- GitHub OIDC role trust restricted to repository and environment.
- KMS used for protected application data.
- Secrets Manager for runtime secrets; never Terraform variables or state.
- Public access blocks remain enabled for private data.
- Private networking for workloads where practical.
- Security groups describe flows, not `0.0.0.0/0` administration access.
- CloudTrail captures the required management activity.
- Logs exclude passwords, tokens, personal data, and full secret-bearing
  payloads.
- Dependency and image scans are reviewed, not ignored.

Use the [IAM access matrix](foundation/iam-access.md) as the source for expected
positive and negative permissions.

## 13. [BUILD] Reliability, performance, and cost

Track:

| Area | Measure |
| --- | --- |
| Availability | Successful requests / total requests |
| Latency | p50, p95, and p99 response time |
| Errors | 4xx, 5xx, retries, and dead letters |
| Pipelines | Duration, throughput, and failure age |
| Models | Quality, drift, staleness, and fallback rate |
| Cost | Service, environment, owner, and workload tag breakdown |

### Availability and scaling

- Multi-AZ for components that require node-level resilience.
- Health checks that represent real readiness.
- Bounded retries with exponential backoff.
- Idempotency for ingestion retries.
- Dead-letter and replay procedures.
- Backpressure rather than unbounded queues.

### Cost guardrails

- Set an AWS Budget alert; it is not a hard spending limit.
- Review Cost Explorer and Cost and Usage Reports.
- Shut down temporary environments.
- Prefer ephemeral test resources.
- Avoid NAT gateway, EKS nodes, load balancers, SageMaker endpoints, Bedrock
  traffic, and GPU capacity until needed.
- Tag resources with `project`, `environment`, `owner`, and expiry/retention
  values.
- Test lifecycle and retention policies against useful recovery requirements.

## 14. [BUILD] Interview demonstration and evidence

By the end of the lab, prepare evidence for these stories:

1. **IaC:** Explain why Terraform state is remote and locked, and show a safe
   no-change plan.
2. **IAM:** Show an allowed `raw/` read and denied `private/` read.
3. **Data platform:** Trace one record from raw to curated or quarantine.
4. **CI/CD:** Show a failed pull-request check and a successful protected
   deployment.
5. **MLOps:** Compare baseline and candidate results and promote an approved
   registry version.
6. **LLMOps:** Show an evaluation that catches a hallucinated warranty detail.
7. **Observability:** Trigger and resolve a controlled alert using a runbook.
8. **Rollback:** Restore the previous approved application/model version.
9. **Cost:** Explain which expensive services are intentionally absent and
   when they would be justified.
10. **Domain:** Explain warranty-data privacy and why claim decisions need
    human oversight, traceability, and quality controls.

Store screenshots and test reports outside Git when they contain resource
IDs, account details, object names, logs, or sensitive plan information. A
sanitized architecture diagram and test summary are usually safe portfolio
evidence.

## 15. Teardown and restart rules

Use teardown only after confirming retention and evidence requirements.

Never casually destroy:

- The Terraform backend state bucket.
- KMS keys needed by retained encrypted objects.
- Application data that must be retained.
- Audit evidence.
- Source code and approved architecture records.

For a disposable workload:

1. Identify the exact Terraform root and workspace.
2. Confirm the AWS account.
3. Review `terraform plan -destroy`.
4. Confirm protected/reused resources.
5. Obtain explicit approval.
6. Destroy only the intended workload.
7. Verify cost-bearing resources are gone.
8. Preserve sanitized evidence and runbook lessons.

Before adding EKS or other private workloads, verify the VPC egress
configuration and live state, then reassess NAT, VPC endpoints, security groups,
and cost. Follow the short-lived EKS plan in section 8.1; do not leave the
cluster or worker capacity running after the evidence window.

## How to choose the next action

Determine the next action from verified evidence rather than from a status
sentence in this document. Start with:

```powershell
cd C:\Users\hakki\projectl\intelligentSoftwarefactory\mlops
git status --short
aws sts get-caller-identity --no-cli-pager
cd infra\environments\dev
terraform init
terraform validate
terraform plan
```

If the verified foundation has no unexpected changes, continue to the first
stage with missing implementation or evidence. Do not recreate completed
resources or assume that earlier reports still represent live AWS state.
