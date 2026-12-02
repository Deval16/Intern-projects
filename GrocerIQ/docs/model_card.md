# Model card — GrocerIQ

## Intended use
Academic demonstration and research into next-item / basket recommendation using the supplied Instacart Market Basket Analysis CSV subset.

## Data coverage
- orders.csv: 3,421,083 rows
- order_products__prior.csv: 1,048,561 rows over 104,042 distinct observed orders
- order_products__train.csv: 1,384,617 rows
- products.csv: 49,688 products
- aisles.csv: 134 rows
- departments.csv: 21 rows

The orders table lists 3,214,874 prior orders. The supplied prior-item file covers 104,042 of those (about 3.24%). It contains observed purchases for 69,220 customers; 44,074 users with a train basket also have observed history.

## Models
1. Popularity baseline from observed prior purchase counts.
2. Association rules using basket support, directional confidence and lift.
3. Item-item collaborative filtering from shared-customer purchase patterns.
4. Content-based filtering using TF-IDF over product name, aisle and department.
5. Hybrid ranking combining collaborative, association, content and popularity signals.

## Evaluation
A deterministic sample of 800 eligible customers was evaluated using the supplied train basket as the next-basket target. NDCG@10 was the primary selection metric.

| Model | Precision@10 | Recall@10 | Hit Rate@10 | NDCG@10 |
|---|---:|---:|---:|---:|
| Popularity | 0.05038 | 0.04506 | 0.36000 | 0.06589 |
| Collaborative filtering | 0.05150 | 0.04777 | 0.37875 | 0.06688 |
| Association rules | 0.01763 | 0.01861 | 0.14500 | 0.02318 |
| Content-based | 0.00388 | 0.00528 | 0.03250 | 0.00498 |
| Hybrid | 0.02513 | 0.02305 | 0.20125 | 0.03123 |

Collaborative filtering was selected because it had the highest NDCG@10 in this sample. The gain over popularity is modest. The results are conditional on incomplete prior history and should not be treated as a full Instacart benchmark.

## Known limitations
- Histories are incomplete because only a subset of prior orders was supplied.
- Missing observed history does not establish that a customer is genuinely new.
- Evaluation is limited to 800 eligible users.
- Product data has no prices, inventory, ratings or transaction amounts.
- Feedback is captured but not used for online training.
- No external user study, A/B test, fairness audit or production traffic test has been completed.
