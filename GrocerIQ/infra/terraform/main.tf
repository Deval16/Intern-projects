data "aws_caller_identity" "current" {}

resource "aws_ecr_repository" "backend" {
  name                 = "groceriq-api"
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

data "aws_iam_policy_document" "apprunner_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals { type = "Service", identifiers = ["build.apprunner.amazonaws.com"] }
  }
}

resource "aws_iam_role" "apprunner_ecr_access" {
  name               = "groceriq-apprunner-ecr-access"
  assume_role_policy = data.aws_iam_policy_document.apprunner_assume.json
}

resource "aws_iam_role_policy_attachment" "apprunner_ecr_access" {
  role       = aws_iam_role.apprunner_ecr_access.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

resource "aws_apprunner_service" "backend" {
  service_name = var.service_name
  source_configuration {
    auto_deployments_enabled = true
    authentication_configuration { access_role_arn = aws_iam_role.apprunner_ecr_access.arn }
    image_repository {
      image_identifier      = "${aws_ecr_repository.backend.repository_url}:${var.image_tag}"
      image_repository_type = "ECR"
      image_configuration {
        port = "8000"
        runtime_environment_variables = {
          ARTIFACT_DIR = "/app/artifacts"
          APP_DB_PATH  = "/tmp/groceriq.sqlite3"
          CORS_ORIGINS = var.frontend_origin
        }
      }
    }
  }
  instance_configuration { cpu = "1 vCPU", memory = "2 GB" }
  health_check_configuration {
    protocol            = "HTTP"
    path                = "/health"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 1
    unhealthy_threshold = 5
  }
  depends_on = [aws_iam_role_policy_attachment.apprunner_ecr_access]
}

output "ecr_repository_url" { value = aws_ecr_repository.backend.repository_url }
output "backend_url" { value = aws_apprunner_service.backend.service_url }
