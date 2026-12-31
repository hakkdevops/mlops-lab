# Warranty AI: cloud foundation

This guide describes the development configuration and the remaining foundation
work. Terraform files describe the intended configuration; they do not prove
that a resource has been applied or that AWS still matches it. Verify the
account and use `terraform plan` before making changes.

## Current layout

- [Development Terraform](../../infra/environments/dev/): the root Terraform
  configuration for the development environment.
- [Backend configuration](../../infra/environments/dev/backend.tf): where
  development state is stored.
- [Infrastructure guide](../../infra/README.md): state setup, AWS account
  checks, and common backend errors.
- [IAM access matrix](iam-access.md): intended identities, trust, permissions,
  and access tests.
- [Warranty AI MLOps Platform Lab](../warranty_ai_mlops_platform_lab.md):
  end-to-end, beginner-friendly stages with completion and resume markers for
  the existing AWS work.

Terraform reads `.tf` files in the directory where it runs. The `dev` directory
is a root module. Its VPC block calls a reusable child module, which contains
individual AWS resources. Resources defined directly in `dev` are not yet
packaged as reusable modules for other environments.

## Development architecture

```text
Terraform in infra/environments/dev
  |-- S3 backend: Terraform state and lock file
  |-- VPC: two Availability Zones
  |     |-- two public and two private subnets
  |     `-- internet gateway and route tables
  |-- application S3 bucket, encrypted using KMS
  |-- ECR repository for container images
  |-- CloudWatch log group
  `-- IAM role for a future ingestion Lambda
```

The configured AWS region is Mumbai (`ap-south-1`). The provider version is
pinned to `5.82.2` and the VPC module to `5.16.0`. AWS service features,
model availability, GPU capacity, quotas, and prices can vary by region.

NAT gateways are disabled in the current VPC configuration. This avoids NAT
gateway charges, but private subnets do not have general outbound internet
access. Future workloads may need NAT or appropriate VPC endpoints; assess
their costs and security before adding them. Workload-specific security groups
are still needed; the default security group is not an application access
design.

## State and application data

| Purpose | Configured bucket | State |
| --- | --- | --- |
| Terraform state | `mlops-warranty-terraform-state` | Backend references this existing bucket; it does not create or manage it. |
| Application data | `warranty-ai-application-mlops` | Terraform defines a separate bucket in `storage.tf`. |

The backend uses key `mlops/terraform.tfstate` and S3 lock files. Do not use
the same bucket/key pair for an unrelated Terraform root configuration. Keep
state, state backups, saved plans, credentials, and `.terraform/` out of Git:
they can contain sensitive data. Commit the provider lock file
`.terraform.lock.hcl` when using Git.

The state bucket was reported as having all four public-access blocks enabled
and S3-managed AES256 encryption. Versioning was enabled by command during
setup, but its final status should be verified. AES256 is encryption at rest,
but it is **not** KMS encryption. Keeping AES256 for the state bucket is the
current decision; if the KMS requirement is interpreted as covering every
bucket, that requirement remains unmet. The application bucket is configured
for KMS encryption separately.

To check the state bucket, run:

```powershell
aws s3api get-bucket-versioning --bucket mlops-warranty-terraform-state --output json
aws s3api get-public-access-block --bucket mlops-warranty-terraform-state
aws s3api get-bucket-encryption --bucket mlops-warranty-terraform-state
```

Expect versioning status `Enabled` and all four public access block settings
to be `true`. If the bucket was just versioned for the first time, AWS
recommends waiting 15 minutes before writing objects, including state.
Changing state encryption to KMS later requires a durable key and tested
permissions for every backend identity; losing key access can block Terraform.
Existing objects do not automatically change encryption when a bucket's
default changes.

## Application storage and retention

The application configuration defines public access blocks, versioning, and
default SSE-KMS encryption using a customer-managed KMS key. Its lifecycle rule
targets only objects under `temporary/`:

- The current version expires after 30 days.
- Noncurrent versions expire 30 days after becoming noncurrent.

Expiration is asynchronous and is not an exact deletion deadline. With
versioning, expiration of the current object creates a delete marker; old
versions may remain until their noncurrent expiration. Never put data that
must be retained under `temporary/`. This rule must not target Terraform state.
The default bucket encryption does not by itself enforce KMS for every
possible upload; review bucket policies if enforcement is required.

The KMS key has a 30-day deletion window and automatic rotation enabled.
Deleting or losing access to the key can make encrypted data unavailable.
Customer-managed KMS keys and requests, S3 storage and requests, and retained
versions can incur costs.

## Other configured resources

- **ECR:** `warranty-ai-dev` uses immutable image tags and scan-on-push.
  Container image storage and applicable scanning features can cost money.
- **CloudWatch:** `/warranty-ai/dev/application` retains logs for 14 days.
  Creating a log group does not configure a workload to send logs to it.
- **IAM:** the ingestion role trusts Lambda and has policies to read `raw/`,
  write `curated/` and `quarantine/`, use the application KMS key through S3 in
  Mumbai, and write logs to the configured application log group. It has no
  queue permissions and does not create a Lambda function. See the
  [IAM access matrix](iam-access.md) for details and test limitations.
- **GitHub OIDC:** an identity provider is defined for GitHub Actions; the
  restricted role, permissions, and workflow are still to be implemented.
- **EKS:** not yet configured; the portfolio places it in Project 3. EKS,
  worker nodes, load balancers, networking, and GPUs can incur charges.

## Safe workflow

1. Check the intended account with `aws sts get-caller-identity`. If using
   multiple profiles, ensure Terraform's backend and provider use the intended
   credentials; they can be configured separately.
2. Set an AWS Budget alert and review the AWS Pricing Calculator. A budget
   alert is not a spending limit.
3. From `infra\environments\dev`, run:

   ```powershell
   terraform init
   terraform fmt -check
   terraform validate
   terraform plan
   ```

4. Review all additions, changes, and deletions before `terraform apply`.
   A plan does not create infrastructure or show its cost. Confirm any
   changes affecting existing state or retained data separately.
5. To inspect tracked resources, use `terraform state list`; follow with a
   plan to check for drift. Do not post state or saved plans publicly.

When changing backend configuration, do not assume `terraform init
-reconfigure` migrates state. Back up state securely and follow Terraform's
state migration instructions if moving an existing state.

## Remaining foundation work

1. Verify the deployed storage settings and lifecycle rule. Confirm that the
   account, budget alert, MFA, and state-bucket versioning are in place.
2. Complete the [IAM access matrix](iam-access.md): finish the ingestion
   permissions as the pipeline is defined, add the other roles, and perform
   positive and negative access tests.
3. Add workload-specific security groups and extract reusable infrastructure
   modules where appropriate. Create and test the required test environment.
4. Add Secrets Manager for runtime secrets and a multi-region CloudTrail trail
   to a separate private, encrypted audit bucket. Do not put secret values in
   Terraform variables, state, plans, outputs, or logs.
5. Add required `project`, `environment`, `owner`, and `expiry` tags. Document
   and test setup, status, and teardown procedures with explicit destructive
   action confirmation. Preserve the state bucket, key access, source code,
   and required portfolio evidence when tearing down workloads.
6. Add Terraform checks and a plan to pull requests, then configure the GitHub
   Actions role with repository and branch or environment restrictions and
   protected approval for apply. Do not store long-lived AWS keys in GitHub.
7. Test access boundaries and record reviewed results without publishing state,
   credentials, or sensitive plan contents. Add EKS in Project 3.

The original portfolio checklist remains the source for full project scope;
these notes describe the current foundation, not a claim of completion.
