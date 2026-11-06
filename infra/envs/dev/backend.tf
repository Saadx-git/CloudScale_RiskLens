# Bucket is supplied at init time so no account ID is tracked:
#   terraform init -backend-config=backend.hcl   (copy backend.hcl.example)
terraform {
  backend "s3" {
    key          = "dev/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
