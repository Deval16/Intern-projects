# GrocerIQ architecture

```mermaid
flowchart TD
 A[Instacart CSV files] --> B[Validation and joins]
 B --> C[Observed prior transactions]
 B --> D[Held-out train baskets]
 C --> E[Feature engineering]
 E --> F1[Popularity]
 E --> F2[Association rules]
 E --> F3[Item-item collaborative filtering]
 E --> F4[TF-IDF content similarity]
 F1 --> G[Offline model comparison]
 F2 --> G
 F3 --> G
 F4 --> G
 D --> G
 G --> H[Selected collaborative filtering]
 G --> I[Saved metrics and model artifacts]
 H --> J[FastAPI inference]
 I --> J
 J --> K[Next.js / React frontend]
 K --> L[Personalized recommendations]
 K --> M[Smart basket]
 K --> N[Catalogue and analytics]
```

## Components

| Component | Responsibility |
|---|---|
| Data ingestion | Read and validate the six CSV files |
| Feature engineering | Customer/product counts, basket pairs and product taxonomy text |
| Model training | Popularity, association rules, item-item CF and TF-IDF |
| Evaluation | Next-basket holdout and ranking metrics |
| Artifact storage | JSON lookup tables and evaluation CSV |
| Inference | Product search, recommendation ranking and explanations |
| Frontend | Customer and basket workflows, catalogue, evaluation dashboard |
| Feedback | SQLite-backed likes/dislikes and basket actions |

## Runtime flow

1. The frontend loads overview, model evaluation, popularity and user IDs from FastAPI.
2. The customer chooses an ID represented in the observed prior dataset.
3. The API ranks candidate items using the selected strategy.
4. Previously observed products are excluded from the returned list.
5. The API returns real product metadata, scores and plain-language reason signals.
6. Basket recommendations use the selected product IDs and historical co-purchase patterns.

The data lacks prices, stock, ratings and checkout information. The app does not invent these fields.
