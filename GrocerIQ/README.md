# GrocerIQ — Grocery Recommendation System

GrocerIQ is a full-stack grocery recommendation research application built from the six CSV files supplied for this project. It combines purchase-frequency ranking, basket association rules, item-item collaborative filtering, TF-IDF product similarity, and a hybrid recommendation strategy. The web interface uses Next.js + React; the API uses FastAPI.

> **Data provenance and limitation:** the supplied `order_products__prior.csv` contains 1,048,561 purchase lines across 104,042 distinct orders. `orders.csv` lists 3,214,874 prior orders. The supplied prior-item file therefore covers about **3.24%** of prior orders listed in the orders table. The system uses only observed purchases. Customers absent from the observed prior-item file are not automatically classified as genuinely new.

## Features

- Product catalogue enriched with aisle and department labels.
- Popularity baseline based on observed purchase-line frequency.
- Association rules reporting support, confidence and lift.
- Item-item collaborative filtering from shared customer histories.
- Content similarity using TF-IDF and cosine similarity over product name, aisle and department.
- Hybrid strategy combining recommendation signals.
- Personalized recommendations for users represented in observed history.
- Basket-based complementary recommendations.
- Similar-product lookup and product search.
- Recommendation explanations using co-purchase and item-neighbour signals.
- Feedback capture (like/dislike/basket actions) persisted locally in SQLite.
- Analytics and model comparison using Precision@10, Recall@10, Hit Rate@10, NDCG@10, catalog coverage and department diversity.

## Evaluation result

The training pipeline used a deterministic sample of 800 eligible users for next-basket evaluation. NDCG@10 is the selection metric.

| Model | Precision@10 | Recall@10 | Hit Rate@10 | NDCG@10 |
|---|---:|---:|---:|---:|
| Popularity | 0.05038 | 0.04506 | 0.36000 | 0.06589 |
| **Collaborative filtering** | **0.05150** | **0.04777** | **0.37875** | **0.06688** |
| Association rules | 0.01763 | 0.01861 | 0.14500 | 0.02318 |
| Content-based | 0.00388 | 0.00528 | 0.03250 | 0.00498 |
| Hybrid | 0.02513 | 0.02305 | 0.20125 | 0.03123 |

Collaborative filtering is selected, but its improvement over popularity is small (NDCG@10 +0.00099). Results are subset-specific and should not be represented as a full-dataset benchmark.

## Repository layout

```text
GrocerIQ/
├── backend/
│   ├── app/main.py
│   ├── tests/test_api.py
│   ├── train.py
│   ├── data/raw/            # place the six source CSVs here
│   ├── artifacts/           # generated model lookup tables
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── app/page.tsx
│   ├── app/globals.css
│   └── package.json
├── docs/
└── infra/terraform/
```

## Run locally

1. Download the six files from the [Instacart Kaggle competition data page](https://www.kaggle.com/competitions/instacart-market-basket-analysis/data).
2. Place them in `backend/data/raw/`: `orders.csv`, `order_products__prior.csv`, `order_products__train.csv`, `products.csv`, `aisles.csv`, `departments.csv`.
3. Create a Python 3.11 virtual environment in `backend/`, then run:

```bash
pip install -r requirements-dev.txt
python train.py --max-eval-users 800
uvicorn app.main:app --reload --port 8000
```

4. In another terminal, run:

```bash
cd frontend
npm install
# Copy .env.example to .env.local
npm run dev
```

Open the frontend at `http://localhost:3000`, API at `http://localhost:8000`, and Swagger at `http://localhost:8000/docs`.

## Git tracking and project bundle

This repository intentionally excludes raw CSVs and generated model JSON artifacts to keep source control manageable. After a fresh clone, follow the training steps above to create the files required by FastAPI. The complete project archive supplied separately contains the six uploaded CSVs and the pre-generated artifacts.

## Implemented scope and limitations

- No product prices, stock status, ratings, sales revenue, checkout or payment are present in the supplied data; none are invented.
- The API does not include real account authentication.
- Feedback is recorded in SQLite but is not automatically fed into online model training.
- SQLite on ephemeral container storage is not durable across service replacement; use managed PostgreSQL before retaining deployed feedback.
- There is no online learning, scheduled retraining, drift monitoring or production traffic telemetry.
- The prior transaction history has incomplete coverage as described above.
- The backend's 12 API integration tests passed locally. The Next.js production build could not be verified in the authoring environment because npm registry access was unavailable.
- Vercel and AWS App Runner deployment configurations are supplied, but no public deployment is claimed until credentials and live health checks are completed.

See `docs/project_report.md`, `docs/architecture.md`, `docs/model_card.md`, `docs/deployment.md`, `docs/test_results.md` and `docs/viva_questions.md`.
