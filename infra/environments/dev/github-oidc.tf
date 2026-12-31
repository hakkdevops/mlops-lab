resource "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"

  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "github_plan" {
  name = "warranty-ai-dev-github-plan"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Principal = {
          Federated = aws_iam_openid_connect_provider.github.arn
        }

        Action = "sts:AssumeRoleWithWebIdentity"

        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
            "token.actions.githubusercontent.com:sub" = "repo:hakkdevops@183829746/mlops-lab@1519569301:pull_request"
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "github_plan_state" {
  name = "warranty-ai-dev-github-plan-state"
  role = aws_iam_role.github_plan.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = "arn:aws:s3:::mlops-warranty-terraform-state"

        Condition = {
          StringLike = {
            "s3:prefix" = ["mlops/*"]
          }
        }
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion"
        ]
        Resource = "arn:aws:s3:::mlops-warranty-terraform-state/mlops/*"
      },
      {
        Effect = "Allow"
        Action = [
          "s3:DeleteObject",
          "s3:GetObject",
          "s3:PutObject"
        ]
        Resource = "arn:aws:s3:::mlops-warranty-terraform-state/mlops/*.tflock"
      }
    ]
  })
}

resource "aws_iam_role_policy" "github_plan_read" {
  name = "warranty-ai-dev-github-plan-read"
  role = aws_iam_role.github_plan.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ec2:Describe*",
          "ecr:DescribeRepositories",
          "ecr:GetLifecyclePolicy",
          "ecr:GetRepositoryPolicy",
          "ecr:ListTagsForResource",
          "iam:GetOpenIDConnectProvider",
          "iam:GetRole",
          "iam:GetRolePolicy",
          "iam:ListRolePolicies",
          "iam:ListAttachedRolePolicies",
          "kms:DescribeKey",
          "kms:GetKeyPolicy",
          "kms:GetKeyRotationStatus",
          "kms:ListAliases",
          "kms:ListResourceTags",
          "logs:DescribeLogGroups",
          "logs:ListTagsForResource",
          "s3:ListAllMyBuckets",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "s3:Get*",
          "s3:ListBucket*"
        ]
        Resource = "arn:aws:s3:::warranty-ai-application-mlops"
      }
    ]
  })
}

resource "aws_iam_role" "github_apply" {
  name = "warranty-ai-dev-github-apply"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Principal = {
          Federated = aws_iam_openid_connect_provider.github.arn
        }

        Action = "sts:AssumeRoleWithWebIdentity"

        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
            "token.actions.githubusercontent.com:sub" = "repo:hakkdevops@183829746/mlops-lab@1519569301:environment:dev"
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "github_apply_state" {
  name = "warranty-ai-dev-github-apply-state"
  role = aws_iam_role.github_apply.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = "arn:aws:s3:::mlops-warranty-terraform-state"

        Condition = {
          StringLike = {
            "s3:prefix" = ["mlops/*"]
          }
        }
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
          "s3:PutObject",
          "s3:DeleteObject"
        ]
        Resource = "arn:aws:s3:::mlops-warranty-terraform-state/mlops/*"
      }
    ]
  })
}

output "github_plan_role_arn" {
  description = "IAM role assumed by pull-request plan workflows."
  value       = aws_iam_role.github_plan.arn
}

output "github_apply_role_arn" {
  description = "IAM role assumed by the protected dev apply workflow."
  value       = aws_iam_role.github_apply.arn
}