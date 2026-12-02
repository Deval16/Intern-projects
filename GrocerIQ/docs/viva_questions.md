# GrocerIQ — Viva questions and answers

## Recommendation systems
1. **What is a recommender system?** A system that ranks items a user may prefer or need based on interactions, item metadata or context.
2. **Why grocery recommendation?** Grocery baskets contain repeated staples and complementary items, making historical co-purchases useful.
3. **What is implicit feedback?** Behaviour such as a purchase, click or add-to-basket rather than an explicit rating.
4. **What is cold start?** Lack of enough user or item interactions to personalize recommendations.
5. **Why use popularity as a baseline?** It gives a transparent benchmark for more complex strategies.

## Dataset and preparation
6. **Which dataset?** Instacart Market Basket Analysis.
7. **What does orders.csv contain?** User and order metadata, including the order split and order number.
8. **What is order_products__prior.csv used for?** Observed historical item lines to fit popularity, basket, customer and item similarity features.
9. **What is order_products__train.csv used for?** Held-out next-basket target items during offline evaluation.
10. **Why merge aisles and departments?** To add human-readable category features for search, analysis and content similarity.
11. **What data issue was found?** Only 104,042 of 3,214,874 prior order IDs listed in orders.csv were represented in the supplied prior items file (about 3.24%).
12. **Did you make synthetic transactions?** No. Only supplied rows were used.
13. **How was data quality checked?** Required columns and duplicate order/product pairs were checked before model fitting.
14. **What is leakage?** Future target information influencing the fitted model or features.

## Algorithms
15. **Explain popularity.** Rank products by observed historical purchase-line frequency.
16. **What is association rule mining?** Discover directional co-purchase patterns between products.
17. **Define support.** Fraction of observed baskets containing both A and B.
18. **Define confidence.** P(B|A), the proportion of baskets with A that also contain B.
19. **Define lift.** Confidence(A→B) divided by the overall support of B.
20. **What is collaborative filtering?** Use collective user-item interaction patterns to infer related items.
21. **Which collaborative filtering approach?** Item-item similarity based on customers who purchased each product.
22. **How is item similarity calculated?** Shared-customer count normalized by the geometric mean of product customer frequencies.
23. **Why item-item instead of user-user?** Item neighbours can be reused for many users and are efficient for basket-based ranking.
24. **What is content-based filtering?** Recommend products with similar descriptive attributes.
25. **What is TF-IDF?** A term weighting that increases the importance of distinctive words across product descriptions.
26. **What is cosine similarity?** Similarity based on the angle between feature vectors.
27. **What is a hybrid model?** A ranker combining more than one recommendation signal.
28. **Did the hybrid model win?** No. Item-item collaborative filtering had the highest NDCG@10 in this evaluation.

## Evaluation
29. **Why not classification accuracy?** The task is to rank a small relevant subset from a large catalogue; top-K ranking metrics better reflect the product experience.
30. **What is Precision@K?** Relevant recommendations in top K divided by K.
31. **What is Recall@K?** Relevant recommendations in top K divided by the number of relevant target items.
32. **What is Hit Rate@K?** Fraction of evaluated users with at least one relevant recommendation in top K.
33. **What is NDCG@K?** Discounted gain of relevant items, normalized by the ideal ranking.
34. **Why NDCG@10?** It rewards relevant items appearing near the top of the ranked list.
35. **What evaluation split was used?** Observed prior transaction history to fit, supplied train basket as the next-basket target.
36. **How many users were evaluated?** A deterministic sample of 800 eligible users with observed prior history.
37. **What is catalogue coverage?** Unique recommended product IDs divided by the total catalogue.
38. **What does department diversity show?** The share of distinct departments in a recommendation list; a simple diversity proxy.
39. **Which model won?** Collaborative filtering, NDCG@10 0.06688 and Recall@10 0.04777.
40. **How much did it improve over popularity?** A modest NDCG@10 increase of 0.00099.

## Engineering and deployment
41. **Why FastAPI?** Typed validation, Python integration and automatic OpenAPI documentation.
42. **Why Next.js?** Component-based React frontend with interactive client-side workflows and Vercel support.
43. **How is retraining avoided on each request?** The API loads precomputed model artifacts at startup.
44. **What does feedback do?** It records likes/dislikes and basket actions in SQLite; it does not currently retrain the recommender.
45. **Why no prices or stock?** The source data does not contain those attributes.
46. **What tests were run?** Twelve API integration tests passed locally with python -m pytest.
47. **Is it deployed publicly?** Not yet. Cloud account authorization and credentials are required.
48. **What is the main production risk?** Incomplete prior customer history and non-durable SQLite storage on ephemeral hosting.
49. **How would you improve it?** Obtain full transaction data, extend temporal validation, test implicit ALS/LightFM and run A/B experiments.
50. **What if the complex model barely beats popularity?** Report that honestly. Grocery popularity is a strong baseline; complexity alone does not guarantee better relevance.
