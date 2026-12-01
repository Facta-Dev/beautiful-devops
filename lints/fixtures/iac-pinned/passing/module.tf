terraform {
  required_version = "~> 1.9.0"
}

provider "aws" {
  version = ">= 5.60.0"
  region  = var.region
}
