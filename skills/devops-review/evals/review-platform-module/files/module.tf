terraform {
}

provider "aws" {
  region = var.region
}

# CI deploy role, wired by hand from the root account
resource "aws_iam_role_policy" "ci_deploy" {
  name = "ci-deploy"
  role = aws_iam_role.ci.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "*"
      Resource = "*"
    }]
  })
}

provider "opensearch" {}
