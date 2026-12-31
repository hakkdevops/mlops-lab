terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.82.2"
    }
  }
}

provider "aws" {
  region = "ap-south-1"
}

data "aws_availability_zones" "available" {
  state = "available"
}


module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.16.0"

  name = "warranty-ai-dev"
  cidr = "10.0.0.0/16"

  azs             = slice(sort(data.aws_availability_zones.available.names), 0, 2)
  public_subnets  = ["10.0.1.0/24", "10.0.2.0/24"]
  private_subnets = ["10.0.11.0/24", "10.0.12.0/24"]

  # Avoid NAT gateway charges during the initial experiment.
  enable_nat_gateway = false

  tags = {
    Project     = "warranty-ai"
    Environment = "dev"
  }
}
# Terraform plan workflow exercise.