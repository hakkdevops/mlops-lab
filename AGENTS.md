# Repository guidance

## Keep implementation and documentation in sync

- Read the relevant implementation and documentation before changing either.
- When a change affects infrastructure, behavior, permissions, configuration,
  costs, or operational steps, update the affected documentation in the same
  change. Review `infra/README.md` and `docs/foundation/` when applicable.
- Clearly distinguish configured resources, observed deployment state, planned
  work, and verified test results. Do not claim AWS changes were deployed or
  tests passed without evidence. Date observations that can become stale.
- Keep the IAM access matrix aligned with the actual trust and permissions
  policies, including resource scope, conditions, and remaining gaps.
- Use relative links between repository documents. Explain operational steps
  in beginner-friendly language and call out destructive actions and costs.

## Infrastructure safety

- Do not run `terraform apply`, `terraform destroy`, or change AWS resources
  without explicit user authorization. Review the intended account and plan
  before any authorized change.
- Protect Terraform state, plans, credentials, sensitive output, and secrets;
  do not commit them or include them in documentation. Keep
  `.terraform.lock.hcl` tracked.
- Use the smallest relevant validation for the change. Report checks not run
  and any limitations; an IAM simulation is not an end-to-end access test.
