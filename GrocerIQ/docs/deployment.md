# Deploy GrocerIQ — Render frontend + backend

The repository's root `render.yaml` defines two free Render services:

- **FastAPI backend:** Python web service in Singapore.
- **Frontend:** static export from Next.js, served via Render's global CDN.

The frontend reads the backend hostname through a Render `fromService` reference, so the API base URL is not hardcoded to a potentially unavailable subdomain. CORS is open for this public demo API (credentials are disabled and no login/session cookie is used).

## What happens during the backend build

1. Installs the API runtime and separate ML training dependencies.
2. Downloads the five non-prior CSV files from the public Instacart mirror on Hugging Face.
3. Streams the first 1,048,561 data rows from the mirror's prior-items CSV. This matches the number of data rows in the supplied `order_products__prior.csv` (header excluded), rather than downloading the complete 578 MB prior file.
4. Uses the genuine transaction and product rows to run the same training pipeline against the available subset.
5. Evaluates the five recommendation strategies on a deterministic sample of 800 eligible users.
6. Converts the generated model lookup artifacts to an indexed SQLite inference store.
7. Deletes the raw CSV files and intermediate JSON/CSV artifacts from the build environment, leaving the SQLite model store for API inference.
8. Starts FastAPI.

No fabricated customer or transaction records are generated. The backend's selected model and recommendation data come from this training run. The HF repository lists the six Instacart CSVs and totals approximately 713 MB; this build downloads only the first 1,048,561 prior-item rows and the other five files unchanged. <https://huggingface.co/datasets/attik/Instacart-Market-Basket-Analysis/tree/main>

**Data provenance nuance:** the deployment rebuild downloads from the public HF mirror, not from the exact local file path uploaded to this conversation. The mirror metadata for the full `orders.csv` and train file matches the supplied files, and the prior file is truncated to the same row count; the exact byte-for-byte match of the truncated prior prefix has not been independently verified.

## Create the Render Blueprint

1. Sign in at https://dashboard.render.com.
2. Connect the GitHub account that owns `Deval16/Intern-projects` and grant Render access to the private repository.
3. Choose **New → Blueprint**.
4. Select `Deval16/Intern-projects`, branch `main`, and root `render.yaml`.
5. Render plans one backend web service and one static frontend. Review the plan before applying it.
6. Wait until both services report **Live**.

The build can take longer than a normal app deployment because it downloads the CSV subset, trains the models and creates the SQLite store.

## Verify both services

Use the actual service URLs in the Render dashboard. Expected URL names (Render may add a suffix if a name is unavailable):

- Frontend: `https://groceriq-web-deval16.onrender.com`
- Backend: `https://groceriq-api-deval16.onrender.com`
- Swagger docs: `/docs`
- Health: `/health`

Verify:

- Backend `/health` returns `status: ok`, `model_loaded: true`, 49,688 products and a non-zero user-history count.
- `/models` returns five model evaluation rows and the selected model.
- `/products?q=banana` returns matching real products.
- `/users` returns eligible user IDs; personalized recommendations for one of them return real catalogue products.
- `POST /recommendations/basket` returns complementary product suggestions for a valid product ID.
- The frontend opens all five main pages: Overview, For You, Smart Basket, Product Catalogue and Model Evaluation.

## Free-tier behaviour and limitations

- The API is on Render's free web service plan and may spin down after 15 minutes of inactivity; its first request after sleep can take about a minute to wake up.
- Static frontend hosting remains available through Render's CDN.
- Feedback writes to SQLite under `/tmp` and is not durable across restarts. This is demo-only; move feedback to managed PostgreSQL if permanent interaction history is needed.
- No paid compute or database service is provisioned by this Blueprint.

The source data's prior-item file is a subset of all prior orders. The training metadata and UI disclose this 3.24% order coverage; users missing from the supplied history are not automatically classified as genuinely new.
