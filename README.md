# GrocerIQ — Grocery Recommendation System

The **GrocerIQ** project lives in [GrocerIQ/](./GrocerIQ/). It is a full-stack grocery recommendation research application built around the user-supplied Instacart Market Basket Analysis data.

## Start here

- [Project overview and metrics](./GrocerIQ/README.md)
- [Start-up instructions](./GrocerIQ/START_HERE.txt)
- [Project report](./GrocerIQ/docs/project_report.md)
- [Architecture](./GrocerIQ/docs/architecture.md)
- [Deployment guide](./GrocerIQ/docs/deployment.md)
- [Model card and evaluation limitations](./GrocerIQ/docs/model_card.md)
- [50 viva questions and answers](./GrocerIQ/docs/viva_questions.md)

## Important repository note

This GitHub repository contains the **source code, API, frontend, tests, documentation and infrastructure templates**. The raw Instacart transaction CSVs and generated recommendation model JSON files are intentionally not committed. The complete project archive supplied separately includes the six uploaded CSV files and the trained model artifacts.

To run from a fresh clone, follow GrocerIQ/START_HERE.txt: place the six Kaggle CSVs in GrocerIQ/backend/data/raw/, install the backend requirements, run python train.py, then start FastAPI and Next.js.

## Current verification

- Backend API integration suite: 12 tests passed locally.
- Offline evaluation sample: 800 eligible users; collaborative filtering was selected using NDCG@10 (0.06688), narrowly above popularity (0.06589).
- Data caveat: supplied prior transaction rows cover only about 3.24% of prior order IDs listed in orders.csv; see the project README and model card.
- Frontend production build and cloud deployment remain unverified. Vercel/AWS setup requires project/account credentials and a live verification step.

No product pricing, inventory, ratings, revenue or checkout functionality is fabricated.
