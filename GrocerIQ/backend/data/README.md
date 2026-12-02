# Backend data directory

Place the six original Instacart CSV files in `raw/`:

- `orders.csv`
- `order_products__prior.csv`
- `order_products__train.csv`
- `products.csv`
- `aisles.csv`
- `departments.csv`

These raw files are not tracked in Git because `orders.csv` exceeds GitHub's standard 100 MB per-file limit. The complete project bundle supplied separately contains the uploaded CSVs and SHA-256 checksums. The training script validates expected columns and writes derived files to `backend/artifacts/`.
