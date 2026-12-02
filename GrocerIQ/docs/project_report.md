# GrocerIQ — Project Report

## 1. Problem statement and motivation
Grocery shoppers frequently purchase recurring staples and complementary products. The project studies how historical transaction baskets can be used to recommend relevant products to customers and suggest complementary items for a current basket.

## 2. Objectives
- Build personalized grocery recommendations from real purchase history.
- Compare popularity, association-rule, collaborative-filtering, content-based and hybrid approaches.
- Evaluate using ranking metrics on held-out next baskets.
- Expose recommendations through a documented API.
- Build an interactive shopping and model-evaluation frontend.
- Record limitations and make the pipeline reproducible.

## 3. Dataset and provenance
The source is the Instacart Market Basket Analysis competition. Six user-supplied files were received: orders.csv, order_products__prior.csv, order_products__train.csv, products.csv, aisles.csv and departments.csv.

Observed counts: 3,421,083 order rows; 1,048,561 prior purchase lines; 1,384,617 train purchase lines; 49,688 products; 134 aisles; and 21 departments. A major coverage issue was detected: orders.csv lists 3,214,874 prior orders, but the uploaded prior item file contains 104,042 distinct order IDs (3.24%). The application uses only observed history and reports this limitation. No transactions were fabricated.

## 4. Preprocessing and feature engineering
The pipeline validates required columns, checks duplicate order/product pairs, joins prior and train items to order metadata, enriches the product catalogue with aisle and department names, and derives per-user product counts and last observed order number. Popularity counts use prior purchase lines. Association rules use unique products within each observed order. Collaborative filtering uses product co-customer counts among the 6,000 most frequently observed products. Content features concatenate product name, aisle and department text.

## 5. Recommendation approaches
**Popularity baseline.** Rank products by observed prior purchase frequency, excluding items already in the customer's history.

**Association rules.** For products A and B, support is the proportion of baskets containing both; confidence(A→B) is the proportion of baskets containing A that also contain B; lift(A→B) is confidence divided by the overall support of B.

**Item-item collaborative filtering.** Product similarity is shared-customer count divided by the square root of the two item customer frequencies. A customer profile is represented by observed products, purchase counts and recency. Neighbour contributions are aggregated to score candidate products.

**Content-based filtering.** TF-IDF vectors are built from product names, aisles and departments. Cosine similarity identifies products with similar catalogue text.

**Hybrid.** Candidate scores combine collaborative, association, content and popularity signals. Hybrid performance is evaluated rather than assumed to be superior.

## 6. Evaluation methodology
Prior purchase records are used for fitting. The supplied train basket is treated as the next-basket target. Evaluation is restricted to customers with at least one observed prior item and uses a deterministic sample of 800 eligible users. NDCG@10 is the primary selection metric.

Precision@K = relevant items in top K / K.
Recall@K = relevant items in top K / all relevant target items.
Hit Rate@K = share of users with at least one relevant item in top K.
NDCG@K discounts relevant items ranked lower and normalizes by ideal DCG.

| Model | Precision@10 | Recall@10 | Hit Rate@10 | NDCG@10 |
|---|---:|---:|---:|---:|
| Popularity | 0.05038 | 0.04506 | 0.36000 | 0.06589 |
| Collaborative filtering | 0.05150 | 0.04777 | 0.37875 | 0.06688 |
| Association rules | 0.01763 | 0.01861 | 0.14500 | 0.02318 |
| Content-based | 0.00388 | 0.00528 | 0.03250 | 0.00498 |
| Hybrid | 0.02513 | 0.02305 | 0.20125 | 0.03123 |

Collaborative filtering is selected, with a modest NDCG@10 gain of 0.00099 over popularity. This is a subset-specific result, not a full-dataset benchmark.

## 7. System architecture
The training script writes model lookup files under backend/artifacts. FastAPI loads these files once at startup and serves search, recommendation, analytics, explanation and feedback endpoints. Next.js/React provides the browser interface. SQLite stores local feedback; deployed SQLite is ephemeral and should be replaced with managed PostgreSQL for durable feedback.

## 8. Testing and deployment
Twelve backend API integration tests passed locally with `python -m pytest -q`. The Next.js production build was not verified in the creation environment because npm registry access was unavailable. Docker, Vercel and AWS App Runner deployment configurations are provided. No public deployment is claimed until cloud account authorization and live URL verification occur.

## 9. Limitations and future work
Prior-history coverage is incomplete; evaluation is small; no online learning, A/B testing, user authentication, durable cloud feedback store or live monitoring has been implemented. Next steps are to obtain the complete prior transaction data, extend temporal evaluation, benchmark implicit ALS/LightFM, tune on validation data, migrate feedback to PostgreSQL and conduct an A/B test.
