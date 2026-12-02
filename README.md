# GrocerIQ — Grocery Recommendation System

GrocerIQ is a full-stack grocery recommendation research application built from the six Instacart CSV files supplied for this project. It combines purchase-frequency ranking, basket association rules, item-item collaborative filtering, TF-IDF product similarity, and a hybrid recommendation strategy.

> **Data limitation:** the supplied `order_products__prior.csv` contains 1,048,560 item rows across 104,042 distinct orders, while `orders.csv` lists 3,214,874 prior orders. The observed prior-item file therefore covers about 3.24% of prior orders listed in the orders table. The system uses only observed purchases; customers without observed history are not assumed to be genuinely new. Evaluation is conditional on the eligible users who have observed prior history.

## Implemented capabilities

- Real product catalogue enriched with aisle and department names.
- Popularity baseline, association rules (support, confidence, lift), item-item collaborative filtering, TF-IDF content similarity, and hybrid ranking.
- Personalized recommendations for customers with observed history; popularity fallback when observed history is absent.
- Basket recommendations, similar products, product search, recommendation explanations, and feedback capture.
- Offline ranking evaluation with Precision@10, Recall@10, Hit Rate@10, NDCG@10, catalogue coverage, and department diversity.
- Next.js + React frontend and FastAPI backend.
- Docker configuration, GitHub Actions workflows, Vercel frontend configuration, AWS App Runner/ECR deployment templates, project report, model card, architecture notes, and viva preparation.

## Evaluation snapshot

Deterministic leave-last-basket-out evaluation on 800 sampled eligible users; NDCG@10 was the primary selection metric.

| Model | Precision@10 | Recall@10 | Hit Rate@10 | NDCG@10 |
|---|---:|---:|---:|---:|
| Popularity | 0.05038 | 0.04506 | 0.36000 | 0.06589 |
| **Collaborative filtering** | **0.05150** | **0.04777** | **0.37875** | **0.06688** |
| Association rules | 0.01763 | 0.01861 | 0.14500 | 0.02318 |
| Content-based | 0.00388 | 0.00528 | 0.03250 | 0.00498 |
| Hybrid | 0.02513 | 0.02305 | 0.20125 | 0.03123 |

Collaborative filtering was selected, but its improvement over popularity is modest (NDCG@10 +0.00099). These results describe the supplied subset and should not be presented as full-competition or production benchmark results.

## Technology

- Frontend: Next.js, React, TypeScript, Tailwind-style custom CSS
- Backend: Python, FastAPI, pandas, NumPy, SciPy, scikit-learn
- Local feedback storage: SQLite
- Backend container: Docker
- Frontend deployment target: Vercel
- Backend deployment target: AWS App Runner with ECR
- CI: GitHub Actions

## Run locally

See the project bundle's `START_HERE.txt` and `docs/deployment.md`.

Backend:
```bash
cd backend
python -m venv .venv
# Activate the environment, then:
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (second terminal):
```bash
cd frontend
npm install
# Copy .env.example to .env.local
npm run dev
```

API documentation is served at `http://localhost:8000/docs`.

## Repository / data notes

- Raw Instacart CSVs are not committed to source control. Download them from the official [Kaggle competition data page](https://www.kaggle.com/competitions/instacart-market-basket-analysis/data) and place them in `backend/data/raw/`.
- Never commit Kaggle credentials, cloud access keys, or `.env` files.
- The full reproducibility bundle contains the actual supplied CSVs and trained artifacts. The GitHub-ready bundle excludes raw transaction CSVs.
- No product prices, stock levels, ratings, sales revenue, checkout, or payment features are fabricated.
- Feedback is captured locally; it is not yet used for online model updates.
- There is no online learning, drift monitoring, or production traffic telemetry.
- The frontend package build was not verified in the creation environment because npm registry access was unavailable; run `npm install && npm run build` before production deployment.
- Deployment configuration is prepared, but a public deployment is not claimed until cloud credentials and live URL checks are completed.

## Documentation

The project bundle includes:
- `docs/project_report.md`
- `docs/architecture.md`
- `docs/model_card.md`
- `docs/deployment.md`
- `docs/test_results.md`
- `docs/viva_questions.md`
