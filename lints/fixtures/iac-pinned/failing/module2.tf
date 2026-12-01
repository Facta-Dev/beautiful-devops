terraform {
  required_version = "~> 1.9.0"

  required_providers {
    opensearch = {
      source = "opensearch-project/opensearch"
    }
  }
}

provider "opensearch" {
  url = var.endpoint
}
