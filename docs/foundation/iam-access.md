# IAM access matrix

This guide distinguishes configured permissions from planned work. Define
actual AWS principals, repository restrictions, resources, and actions before
deploying additional policies. Terraform configuration alone does not prove
the current AWS state.

An IAM role has two different parts:

- A **trust policy** defines who or what can assume the role.
- A **permissions policy** defines what an assumed role may do. Access can
  also depend on bucket policies, KMS key policies, permission boundaries,
  organization policies, and explicit denies.
 
## Planned roles

| Role | Intended trusted identity | Required access to design | Status |
| --- | --- | --- | --- |
| Terraform deployment | Authorized human federation or deployment automation; specify the exact principal. | Only operations needed to manage approved infrastructure, backend state and lock objects, and relevant KMS keys. Do not grant application-secret read access unless required. | Not defined in this configuration. |
| GitHub Actions | GitHub OIDC provider with the expected audience and exact repository plus approved branch or environment subject. | Separate plan and apply permissions as appropriate; limit access to approved resources. Protect apply with environment approval. | The provider is defined; the role, trust policy, permissions, workflow, and protected environment are not yet defined. |
| Ingestion | AWS Lambda service. | Read `raw/`, write `curated/` and `quarantine/`, use the application KMS key through S3 in Mumbai, and write to the configured application log group. Add queue actions only when required. | Role, trust, storage policy, and scoped log-writing policy are defined in `iam.tf`; the Lambda function and queue permissions are not defined. |
| Application runtime | The selected workload identity, such as a future EKS workload role; configure trust for the chosen mechanism. | Only resources and runtime secrets actually needed by the application. No IAM or network administration. | Not defined; EKS is deferred to Project 3. |
| Read-only review | Authorized reviewer federation; specify the exact principal. | Read-only access to the agreed resources and evidence; exclude secrets and application data unless explicitly needed. | Not defined. |

### Ingestion permissions

The trust policy allows the Lambda service to assume the role. Its separate
inline policy grants:

- `s3:GetObject` on application-bucket objects under `raw/`.
- `s3:PutObject` on application-bucket objects under `curated/` and
  `quarantine/`.
- `kms:Decrypt` and `kms:GenerateDataKey` on the application KMS key, with
  `kms:ViaService` restricted to `s3.ap-south-1.amazonaws.com`.
- `logs:CreateLogStream` and `logs:PutLogEvents` on streams belonging to the
  configured `/warranty-ai/dev/application` log group.

The logging policy is limited to the configured log group; it does not grant
`logs:CreateLogGroup`, listing, deletion, or queue access. The log group must
exist before the function writes logs. These policies do not create a function,
event route, or queue. Bucket and KMS key policies, other permissions, and
explicit denies can affect effective access.

On 2026-12-13, the user reported a `terraform plan` with no changes after
refreshing the ingestion role and its storage policy, and later reported
applying the logging policy. These are point-in-time observations, not proof
of current state or successful end-to-end access.

### GitHub Actions identity provider

The [development configuration](../../infra/environments/dev/github-oidc.tf)
defines GitHub's OIDC provider with audience `sts.amazonaws.com`. The user
reported applying it on 2026-12-13. This provider alone does not grant GitHub
access to AWS: an IAM role, restrictive trust policy, permissions, and workflow
are still needed. The intended deployment branch is `main`.

## Implementation order

1. Identify the AWS accounts and approved human identity mechanism without
   putting credentials in source control. Use federation and temporary
   credentials; enable MFA for the administrator.
2. For each workload, list the resources, required actions, and identity that
   will assume its role. Grant access to specific resource ARNs and S3 prefixes
   where the service supports it; avoid broad permissions added merely for
   convenience.
3. Verify the configured ingestion storage and log-writing permissions. Add
   queue permissions only when the pipeline uses a queue. KMS access must be
   allowed by the relevant IAM and key policies.
4. Configure the GitHub Actions role and workflow after confirming the
   repository and protected environment. Restrict its trust policy using the
   provider audience and subject claims; enforce the `main` branch on the
   protected environment when using an environment subject. Do not use
   long-lived AWS access keys as GitHub secrets.
5. Define deployment, runtime, and review roles around their actual users and
   resources. Document both allowed actions and explicit exclusions.

## Verify the boundaries

Use authorized test identities and a non-production environment. Record the
test outcome and date, not credentials, state, sensitive data, or secret values.
Do not treat a failed test caused by unrelated missing permissions as proof
that the intended boundary works.

| Identity | Positive test | Negative test |
| --- | --- | --- |
| Ingestion role | Access an explicitly permitted test object and write required logs, once permissions exist. | Access outside the approved prefixes or change IAM/networking. |
| Application role | Read only the application resources it needs. | Change IAM or networking, or access an unrelated secret. |
| Deployment role | Plan and manage an approved test resource. | Read application secret values when not required. |
| Read-only reviewer | Inspect an approved resource. | Modify it or read a restricted secret. |
| Anonymous user | None for private application data. | Read an application-bucket object. |

An IAM policy simulation can provide an initial check, but it does not prove
that a Lambda function can use S3 and KMS successfully. Use actual object ARNs,
not placeholder values such as `${BucketName}` and `${KeyName}`, and check
missing context values. The saved simulation observed during documentation
review used placeholder values and returned `implicitDeny` with missing
`kms:ViaService` context; it does not establish whether the intended raw
object access is allowed. Test the real workload and relevant resource and KMS
policies separately.

On 2026-12-13, the user reported these IAM simulation results for the ingestion
role:

| Action | Application log group | Other log group |
| --- | --- | --- |
| `logs:CreateLogStream` | allowed | implicitDeny |
| `logs:PutLogEvents` | allowed | implicitDeny |

These are simulated policy decisions for test log-stream ARNs, not proof that
a Lambda function has written logs or that all runtime access controls work.

On the same date, the user reported these simulations for the ingestion role:

| Action | Test resource or context | Result |
| --- | --- | --- |
| `s3:GetObject` | Application bucket `raw/` | allowed |
| `s3:GetObject` | Application bucket `private/` | implicitDeny |
| `s3:PutObject` | Application bucket `curated/` | allowed |
| `s3:PutObject` | Application bucket `quarantine/` | allowed |
| `s3:PutObject` | Application bucket `raw/` | implicitDeny |
| `kms:Decrypt` and `kms:GenerateDataKey` | Application key through S3 in Mumbai | allowed |
| `kms:Decrypt` | Application key through EC2 in Mumbai | implicitDeny |

These are IAM simulations, not end-to-end access tests. Actual access also
depends on the KMS key policy, bucket policy, and other applicable controls.

Before granting production access, review the actual policy, trust conditions,
KMS key permissions, and test results. IAM roles alone do not ensure
least privilege.
