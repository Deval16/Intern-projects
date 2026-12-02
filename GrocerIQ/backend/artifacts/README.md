# Trained model artifacts

Run `python train.py --max-eval-users 800` from this `backend/` directory after placing all six source CSVs in `data/raw/`.

The training process creates the JSON model lookup tables and CSV evaluation outputs consumed by `app/main.py`. These generated artifacts are not tracked in this source-only GitHub repository because the full artifact bundle is distributed separately with the project ZIP.

The API will not start until training has produced `metadata.json`, `product_catalog.json`, `popular.json`, `user_history.json`, `association_rules.json`, `cf_neighbors.json`, `content_neighbors.json`, and `model_evaluation.csv`.
