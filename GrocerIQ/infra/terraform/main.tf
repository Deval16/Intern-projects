data "aws_caller_identity" "current" {}

resource "aws_ecr_repository" "backend" {
  name                 = "groceriq-api"
  image_tag_mutability = "MUTABLE"
  force_delete         = false

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = {
    Project = "GrocerIQ"
  }
}

data "aws_iam_policy_document" "ecs_tasks_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "groceriq-ecs-task-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "ecs_infrastructure_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "infrastructure" {
  name               = "groceriq-ecs-express-infrastructure"
  assume_role_policy = data.aws_iam_policy_document.ecs_infrastructure_assume.json
}

resource "aws_iam_role_policy_attachment" "infrastructure" {
  role       = aws_iam_role.infrastructure.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices"
}

resource "aws_ecs_express_gateway_service" "backend" {
  service_name            = var.service_name
  execution_role_arn      = aws_iam_role.execution.arn
  infrastructure_role_arn = aws_iam_role.infrastructure.arn
  cpu                     = "1024"
  memory                  = "2048"
  health_check_path       = "/health"
  wait_for_steady_state   = true

  primary_container {
    image          = "${aws_ecr_repository.backend.repository_url}:${var.image_tag}"
    container_port = 8000

    environment {
      name  = "PORT"
      value = "8000"
    }

    environment {
      name  = "ARTIFACT_DIR"
      value = "/app/artifacts"
    }

    environment {
      name  = "APP_DB_PATH"
      value = "/tmp/groceriq.sqlite3"
    }

    environment {
      name  = "CORS_ORIGINS"
      value = var.frontend_origin
    }
  }

  scaling_target {
    auto_scaling_metric      = "AVERAGE_CPU"
    auto_scaling_target_value = 70
    min_task_count           = 1
    max_task_count           = 2
  }

  tags = {
    Project = "GrocerIQ"
  }

  depends_on = [
    aws_iam_role_policy_attachment.execution,
    aws_iam_role_policy_attachment.infrastructure
  ]
}

output "ecr_repository_url" {
  value       = aws_ecr_repository.backend.repository_url
  description = "Push the GrocerIQ Docker image to this ECR repository."
}

output "backend_url" {
  value       = try(one([for p in aws_ecs_express_gateway_service.backend.ingress_paths : p.endpoint if p.access_type == "PUBLIC"]), null)
  description = "Public HTTPS endpoint of the ECS Express Mode backend."
}

output "backend_service_arn" {
  value       = aws_ecs_express_gateway_service.backend.service_arn
  description = "ECS Express Mode service ARN."
}
