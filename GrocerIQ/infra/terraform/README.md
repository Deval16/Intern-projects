# Amazon ECS Express Mode deployment template

This Terraform configuration creates an ECR image repository, the required ECS task execution and infrastructure IAM roles, and an Amazon ECS Express Mode service for the FastAPI container.

**Do not use AWS App Runner for a new account:** AWS closed App Runner to new customers on April 30, 2026. ECS Express Mode is the current AWS-managed container path for new customers.

## Prerequisites
- AWS account with billing enabled and an AWS Budget alert configured.
- AWS CLI v2 authenticated to the intended AWS account and region.
- Docker Desktop.
- Terraform >= 1.5.
- Frontend deployed on Vercel so its public origin is known.
- Generated files present in `backend/artifacts/`.

## Initial deployment order
1. Run `terraform init` and `terraform validate` in this directory.
2. Create ECR, IAM roles and permissions with the targeted Terraform apply described in `../../docs/deployment.md`.
3. Build the Docker image from the repository root and push it to the generated ECR URL.
4. Run a full `terraform apply` to create the ECS Express Mode service.
5. Set `NEXT_PUBLIC_API_URL` in Vercel to the public `backend_url` output and redeploy.
6. Verify the frontend and API health endpoint.

The configured Fargate task uses 1 vCPU and 2 GB RAM, with one minimum task and two maximum tasks. ECS Express Mode has no separate service fee, but Fargate, ALB, CloudWatch and data transfer are billable. Read the current AWS pricing before provisioning.

SQLite is configured under `/tmp` in the container and is ephemeral. Do not rely on it as durable production feedback storage.
