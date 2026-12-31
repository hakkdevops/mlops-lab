# Terraform infrastructure guide

This guide explains how to set up Terraform state for the warranty AI platform
and troubleshoot common AWS authentication and backend errors.

## What is Terraform state?

Terraform state is a record of the infrastructure Terraform manages. Terraform
uses it to compare the resources it knows about with the configuration and the
real resources in AWS.

State can contain sensitive data. Do not commit state files, backups, plans, or
the `.terraform` directory to Git. Protect state with restricted access and
secure backups. The `.terraform.lock.hcl` dependency lock file is different
from a state lock file and should normally be committed.

## What does the S3 backend do?

The [backend configuration](environments/dev/backend.tf) tells Terraform where to store
its state. Its settings mean:

| Setting | Meaning |
| --- | --- |
| `bucket` | Name of the existing S3 bucket that holds the state. S3 bucket names are globally unique. |
| `key` | The state object's path inside the bucket, for example `mlops/terraform.tfstate`. It is not an encryption key. |
| `region` | The bucket's actual AWS region, for example `ap-south-1` for Mumbai. |
| `encrypt` | Requests server-side encryption for the state object. |
| `use_lockfile` | Uses an S3 lock file to prevent concurrent operations on the same state. Requires Terraform 1.10 or later. |

Use a different `key` for each separate Terraform configuration or environment,
such as `warranty-ai/dev/terraform.tfstate` and
`warranty-ai/prod/terraform.tfstate`. The identity running Terraform needs
permission to access the bucket, state object, and lock object, including
permission to delete the lock object.

**The backend block does not create the bucket.** The bucket must already
exist before `terraform init` can initialize the S3 backend.

## Choosing a region

`ap-south-1` (Mumbai) is a reasonable starting point for an India-based
platform. AWS provides EKS, SageMaker AI, and Bedrock endpoints there. Check
the availability, cost, and account quotas for specific features, models,
and GPU instance types before relying on them.

The backend region must match the bucket's location. The AWS provider's
region controls where Terraform manages regional resources and can be
configured separately. Changing the backend region does not move a bucket.

## Check the active AWS account and buckets

Run these commands in PowerShell:

```powershell
aws sts get-caller-identity
aws configure list-profiles
aws s3api list-buckets --no-cli-pager
```

Compare the account ID returned by STS with the account you intend to use.
To check a named profile, add `--profile profile-name` to the relevant
command. Terraform's backend and provider can use different credentials, so
verify the credentials each actually uses.

Check an existing bucket's region:

```powershell
aws s3api get-bucket-location --bucket YOUR-BUCKET-NAME
```

A `null` location means `us-east-1`; `EU` means `eu-west-1`.
Listing your account's buckets does not prove a name is available: bucket
names are shared across AWS accounts.

## Create the state bucket

Choose a unique bucket name and confirm the account with
`aws sts get-caller-identity` before creating anything. For example, to create
a bucket in Mumbai using the AWS CLI:

```powershell
aws s3api create-bucket `
  --bucket YOUR-UNIQUE-BUCKET-NAME `
  --region ap-south-1 `
  --create-bucket-configuration LocationConstraint=ap-south-1

aws s3api put-bucket-versioning `
  --bucket YOUR-UNIQUE-BUCKET-NAME `
  --region ap-south-1 `
  --versioning-configuration Status=Enabled

aws s3api put-public-access-block `
  --bucket YOUR-UNIQUE-BUCKET-NAME `
  --region ap-south-1 `
  --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

S3 encrypts new objects by default. Configure a KMS key separately if the
project requires KMS encryption, and grant the Terraform identity the
necessary KMS permissions. Restrict bucket access to authorized identities
and keep application data in a separate bucket.

Alternatively, create the bucket with a **separate Terraform bootstrap
configuration** containing an `aws_s3_bucket` resource and the appropriate
security settings. Initially, that configuration uses local state because the
bucket does not exist yet. Protect and back up the bootstrap state; it can also
be migrated to a different, already existing secure backend. Do not rely solely
on the bucket being created to hold the state needed to recover that bucket.

## Initialize the backend

Update [environments/dev/backend.tf](environments/dev/backend.tf) with your bucket name and its actual
region. Then, from the directory containing that configuration, run:

```powershell
terraform init
```

If Terraform reports that the backend configuration changed, follow its
instructions. `terraform init -reconfigure` selects the new configuration
without moving existing state. If existing state must be moved, back it up
securely and use `terraform init -migrate-state` instead; do not treat an empty
new backend as your existing infrastructure state.

Pin the AWS provider and module versions in your infrastructure configuration
to avoid unexpected upgrades. Commit the provider dependency lock file,
`.terraform.lock.hcl`, but not state files.

For the development architecture and IAM plan, see the
[cloud foundation guide](../docs/foundation/README.md).

## Troubleshooting

- **`NoSuchBucket` / 404:** The configured bucket does not exist. Create it
  first, or correct the name. If it was just created, wait briefly and retry.
- **301, requested region differs from actual location:** Set `region` to the
  bucket's actual region. A bucket cannot be moved to another region by
  changing this setting; create a different bucket and migrate state if needed.
- **`AccessDenied`:** Verify the AWS identity and its S3 and, if applicable,
  KMS permissions. Do not assume a globally named bucket belongs to you.
- **AWS CLI appears stuck:** Cancel with Ctrl+C and try
  `aws sts get-caller-identity --no-cli-pager --cli-connect-timeout 5 --cli-read-timeout 10`.
  Check your network, proxy, VPN, and credentials if it times out. If you use
  AWS IAM Identity Center, sign in with `aws sso login --profile profile-name`.
- **Unexpected or missing state after changing the backend:** Stop before
  applying changes. Check the bucket, key, workspace, account, and region;
  migrate the existing state rather than accidentally starting a new one.

For current regional availability, see the AWS documentation for
[EKS](https://docs.aws.amazon.com/general/latest/gr/eks.html),
[SageMaker AI](https://docs.aws.amazon.com/general/latest/gr/sagemaker.html),
and [Bedrock](https://docs.aws.amazon.com/general/latest/gr/bedrock.html).
