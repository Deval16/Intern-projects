# GrocerIQ — Grocery Recommendation System

GrocerIQ is a full-stack grocery recommendation research application built from the Instacart Market Basket Analysis dataset. It combines popularity ranking, basket association rules, item-item collaborative filtering, TF-IDF content similarity and a hybrid strategy. The frontend is Next.js/React; the API is FastAPI.

## Deployment

The root `render.yaml` defines a free Render backend service and static frontend. Render rebuilds the real recommendation models from the public Instacart mirror subset, stores the model lookup data in SQLite, and starts the FastAPI service. No paid service or Render database is provisioned.

Deployment instructions: [docs/deployment.md](docs/deployment.md).

The deployment is not live until the Blueprint has been approved, both services show **Live**, the backend `/health` endpoint returns `status: ok`, and the frontend can retrieve product/recommendation data.

## Recommendation capabilities

- Product catalogue enriched with aisle and department names.
- Popularity baseline based on observed purchase-line frequency.
- Association rules with support, confidence and lift.
- Item-item collaborative filtering from shared customer histories.
- Content similarity using TF-IDF over product name, aisle and department.
- Hybrid recommendation ranking.
- Personalized recommendations for users with observed history.
- Basket-based complementary recommendations.
- Similar-product lookup and product search.
- Recommendation explanations and feedback capture.
- Offline comparison with Precision@10, Recall@10, Hit Rate@10, NDCG@10, catalog coverage and department diversity.

## Offline model evaluation

The documented evaluation is a deterministic next-basket sample of 800 eligible users, using NDCG@10 as the selection metric.

| Model | Precision@10 | Recall@10 | Hit Rate@10 | NDCG@10 |
|---|---:|---:|---:|---:|
| Popularity | 0.05038 | 0.04506 | 0.36000 | 0.06589 |
| **Collaborative filtering** | **0.05150** | **0.04777** | **0.37875** | **0.06688** |
| Association rules | 0.01763 | 0.01861 | 0.14500 | 0.02318 |
| Content-based | 0.00388 | 0.00528 | 0.03250 | 0.00498 |
| Hybrid | 0.02513 | 0.02305 | 0.20125 | 0.03123 |

Collaborative filtering is selected, but its improvement over popularity is modest (NDCG@10 +0.00099). These results apply to the supplied subset and are not a full Instacart benchmark.

## Dataset coverage caveat

The supplied `order_products__prior.csv` contains 1,048,561 purchase rows, while `orders.csv` lists 3,214,874 prior orders. This is about **3.24% prior-order coverage**. The system uses only observed purchases; missing history is not treated as proof a customer is genuinely new.

## Stack

- Frontend: Next.js 16, React 19, TypeScript, responsive CSS.
- Backend: FastAPI, Uvicorn, SQLite-backed inference store.
- Training: pandas, NumPy, SciPy, scikit-learn.
- Deployment: Render Blueprint (FastAPI web service + static frontend).

The runtime API uses an indexed SQLite model store rather than loading all JSON model dictionaries and a TF-IDF matrix at startup. The local SQLite-backed API passed 12 integration tests and API smoke checks.

## Run locally

1. From `GrocerIQ/backend`, install runtime dependencies: `pip install -r requirements.txt`.
2. If generated JSON/CSV artifacts are present, run `python build_artifact_store.py`. To retrain instead, place the six Kaggle CSVs in `backend/data/raw/`, run `pip install -r requirements-dev.txt`, then `python train.py --max-eval-users 800` followed by `python build_artifact_store.py`.
3. Start the API: `uvicorn app.main:app --reload --port 8000`.
4. In another terminal, run `cd GrocerIQ/frontend && npm install && npm run dev`.

Frontend: `http://localhost:3000`; API: `http://localhost:8000`; Swagger: `http://localhost:8000/docs`.

## Scope and limitations

- No prices, stock status, ratings, sales revenue, checkout or payment data is present in the source; none is invented.
- No real account authentication is included.
- Feedback is captured in SQLite but not used for online model updates; Render free filesystem storage is not durable.
- No online learning, scheduled retraining, drift monitoring, production traffic telemetry or A/B testing is claimed.
- Render rebuilds from the public HF mirror: it downloads five CSVs unchanged and streams the first 1,048,561 prior-item rows. The full orders/train file metadata matches the uploaded copies; byte-for-byte identity of the prior prefix has not been independently confirmed.
- The Next.js production build has not yet been verified in Render; check build logs and the public site.

See [project report](docs/project_report.md), [architecture](docs/architecture.md), [model card](docs/model_card.md), [deployment guide](docs/deployment.md), [test results](docs/test_results.md) and [50 viva questions](docs/viva_questions.md).
