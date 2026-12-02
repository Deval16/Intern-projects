# Deployment handoff — Vercel + Amazon ECS Express Mode (not Render)

This repository contains deployment templates. No live cloud resources or public URLs are claimed until the cloud setup has been completed and live endpoints have been checked.

## Important AWS service change

AWS App Runner stopped accepting new customers on April 30, 2026. This project uses Amazon ECS Express Mode instead. ECS Express Mode provisions the ECS/Fargate service, load balancer, HTTPS endpoint, scaling and monitoring around a container image. AWS does not add a separate ECS Express Mode service fee, but the underlying Fargate, Application Load Balancer, CloudWatch and data-transfer resources are billable. Review the AWS Pricing Calculator and set an AWS Budget before creating resources.

References:
- https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html
- https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-overview.html

## 1. Prepare the model artifacts locally

The GitHub repository excludes raw Kaggle CSVs and generated model artefacts. The separate `GrocerIQ_github_ready.zip` archive contains the trained artefacts.

1. Clone `https://github.com/Deval16/Intern-projects.git`.
2. Extract `GrocerIQ_github_ready.zip` into a temporary folder.
3. Copy the complete `GrocerIQ/backend/artifacts/` directory from the extracted archive into the cloned repository, replacing the partial placeholder files.
4. Commit and push these generated artifacts to GitHub. They are approximately 37 MB in total; no individual generated file exceeds GitHub's standard 100 MB file-size limit.
5. Do not copy `backend/data/raw/*.csv` to the GitHub repository. The raw `orders.csv` is larger than GitHub's 100 MB per-file limit.

After copying, verify that the backend artefacts include:
- `association_rules.json`
- `cf_neighbors.json`
- `content_neighbors.json`
- `popular.json`
- `product_catalog.json`
- `user_history.json`
- `metadata.json`
- `model_evaluation.csv`

The Dockerfile copies `backend/artifacts/` into the backend image, so these files must exist in the cloned repository before the backend image is built.

## 2. Deploy the frontend on Vercel

1. Sign in at https://vercel.com using the GitHub account that owns `Deval16/Intern-projects`.
2. Import the private repository `Intern-projects`; grant Vercel access to that repository if prompted.
3. Set the Root Directory to `GrocerIQ/frontend`.
4. Use the Next.js framework preset and Node.js 22.
5. Deploy once to obtain the public Vercel hostname. The app will not load recommendation data until its API environment variable is set.
6. In Project Settings → Environment Variables, set `NEXT_PUBLIC_API_URL` to the backend HTTPS URL after ECS Express Mode is deployed.
7. Redeploy the Vercel project after changing the environment variable.

Vercel's Git integration supports importing a repository, selecting its root directory and setting environment variables: https://vercel.com/docs/git

## 3. Deploy the backend on Amazon ECS Express Mode

Prerequisites: an AWS account with billing enabled, AWS CLI v2, Docker Desktop, Terraform >= 1.5, an AWS region with ECS/Fargate support, and permission to create ECR, IAM, ECS Express Mode and related networking resources. The default project region is `ap-south-1`.

First, open AWS Billing and create a budget alert. Then use a local terminal from the cloned repository:

```bash
cd GrocerIQ/infra/terraform
terraform init
terraform validate
```

Create the image registry and the two IAM roles first. Substitute the Vercel origin you received in step 2:

```bash
terraform apply \
  -target=aws_ecr_repository.backend \
  -target=aws_iam_role.execution \
  -target=aws_iam_role.infrastructure \
  -target=aws_iam_role_policy_attachment.execution \
  -target=aws_iam_role_policy_attachment.infrastructure \
  -var='frontend_origin=https://YOUR-VERCEL-HOSTNAME'
```

Get the ECR repository URL:

```bash
terraform output -raw ecr_repository_url
```

Authenticate Docker, build the backend image from the repository root and push it. Replace the placeholders with the ECR URL and AWS region from your own AWS account:

```bash
aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin YOUR_ACCOUNT_ID.dkr.ecr.ap-south-1.amazonaws.com
docker build --platform linux/amd64 -t YOUR_ECR_URL:latest ./GrocerIQ/backend
docker push YOUR_ECR_URL:latest
```

Then create the ECS Express Mode service:

```bash
cd GrocerIQ/infra/terraform
terraform apply -var='frontend_origin=https://YOUR-VERCEL-HOSTNAME'
```

Terraform outputs the public HTTPS backend URL and service ARN. Test:
- `https://YOUR-BACKEND-URL/health`
- `https://YOUR-BACKEND-URL/docs`

The health endpoint must report `status: ok` and `model_loaded: true`.

## 4. Connect Vercel to the backend

In Vercel → Project → Settings → Environment Variables, set:

```text
NEXT_PUBLIC_API_URL=https://YOUR-BACKEND-URL
```

Redeploy the frontend. Verify the Overview, For You, Smart Basket, Product Catalogue and Model Evaluation screens through the public URL.

## 5. Persistence warning

The current feedback API uses SQLite under `/tmp`. This storage is ephemeral in a container and is not durable across replacement. Do not rely on feedback history being retained. Before treating the app as a production service, move feedback storage to managed PostgreSQL or another durable store. Managed databases add separate costs and are intentionally not provisioned by the default Terraform.

## 6. Cost and cleanup

ECS Express Mode itself has no additional service fee, but the underlying Fargate task, Application Load Balancer, CloudWatch logs/metrics and outbound data transfer are billable. One minimum running task is configured. Use the AWS Pricing Calculator for the selected region and create a budget alert before applying Terraform.

To remove the deployment when finished, run `terraform destroy` from `GrocerIQ/infra/terraform` and confirm that the ECS service, load balancer and related resources have been removed. Delete the ECR repository separately only after you no longer need the image.
