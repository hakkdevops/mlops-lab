resource "aws_ecr_repository" "application" {
  name                 = "warranty-ai-dev"
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}