# GrocerIQ — Grocery Recommendation System

The full project source, ML training pipeline, FastAPI backend, Next.js frontend and viva documentation are in [GrocerIQ/](./GrocerIQ/).

## Start here

- [Project overview and metrics](./GrocerIQ/README.md)
- [Local setup](./GrocerIQ/START_HERE.txt)
- [Project report](./GrocerIQ/docs/project_report.md)
- [Architecture](./GrocerIQ/docs/architecture.md)
- [Render deployment guide](./GrocerIQ/docs/deployment.md)
- [Model card and evaluation limitations](./GrocerIQ/docs/model_card.md)
- [50 viva questions and answers](./GrocerIQ/docs/viva_questions.md)

## Cloud deployment

The root `render.yaml` declares a free Render FastAPI backend and a static Next.js frontend. During the backend build, the genuine Instacart CSV subset is downloaded from a public Hugging Face mirror and the model lookup database is rebuilt from those transactions. No synthetic transactions are created and no paid services are configured.

The deployment is **not yet live**. Render workspace selection and approval of the reviewed Blueprint plan are still required. Public URLs should only be shared after both services show Live and the API/frontend have been tested.

## Verification snapshot

- Backend SQLite API: 12 integration tests passed locally.
- API smoke tests: health, overview, models, search, popular products, personalized recommendations and basket recommendations passed locally.
- Offline evaluation: 800 eligible users; collaborative filtering selected using NDCG@10 (0.06688), narrowly above popularity (0.06589).
- Data caveat: supplied prior purchases cover about 3.24% of the prior order IDs listed in `orders.csv`.
- Next.js production build and public cloud deployment are not yet verified.

No product pricing, inventory, ratings, sales revenue or checkout functionality is fabricated.
