terraform {
  required_version = "~> 1.9.0"

  required_providers {
    opensearch = {
      source  = "opensearch-project/opensearch"
      version = ">= 2.2.0"
    }
  }
}

provider "opensearch" {
  url = var.endpoint
}
