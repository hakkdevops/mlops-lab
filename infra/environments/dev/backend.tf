terraform {
  backend "s3" {
    bucket       = "mlops-warranty-terraform-state"
    key          = "mlops/terraform.tfstate"
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true
  }
}