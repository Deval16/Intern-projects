# Deployment handoff — Vercel + AWS App Runner (not Render)

The repository has deployment configuration, but no live cloud resources or public URLs are claimed. AWS App Runner/ECR can incur charges; approve costs before provisioning.

## Prepare the source

1. Add the six Instacart CSVs to `backend/data/raw/`.
2. From `backend/`, install requirements and run `python train.py --max-eval-users 800`.
3. Confirm `backend/artifacts/` contains the generated JSON and CSV outputs.
4. Build and test the API locally before building the container.

## Frontend — Vercel

- Import the GitHub repository.
- Set project root to `GrocerIQ/frontend`.
- Choose Next.js.
- Set `NEXT_PUBLIC_API_URL` to the public API origin after backend deployment.
- Deploy and verify the public application screens.

## Backend — AWS App Runner

Prerequisites: AWS account, AWS CLI, Docker, Terraform >= 1.5 and authorization to create ECR/App Runner resources.

1. Provision the ECR repository and App Runner service using the Terraform configuration.
2. Build the backend image from `GrocerIQ/backend/Dockerfile` after model artifacts exist.
3. Push the image to ECR and wait for App Runner deployment.
4. Verify `/health` and `/docs`.
5. Set Vercel's `NEXT_PUBLIC_API_URL` to the App Runner URL and redeploy.

## Deployment automation

The manual GitHub Actions workflow expects AWS OIDC/ECR configuration and Vercel project credentials. Configure repository secrets only after confirming the AWS and Vercel resources exist.

## Persistence warning

The feedback endpoint currently uses SQLite. In a container, local SQLite storage is not durable across replacement. Use managed PostgreSQL before relying on deployed feedback retention.
