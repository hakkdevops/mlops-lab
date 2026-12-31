resource "aws_cloudwatch_log_group" "application" {
  name              = "/warranty-ai/dev/application"
  retention_in_days = 14
}