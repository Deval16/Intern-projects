"""Train grocery recommenders from the supplied Instacart CSV files.

The uploaded prior transactions are incomplete relative to orders.csv. The pipeline
uses only observed prior transactions and records this limitation in metadata.
"""
from __future__ import annotations
import argparse, json, math, os, time, itertools, warnings
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
ART = ROOT / "artifacts"
ART.mkdir(parents=True, exist_ok=True)
RANDOM_SEED = 42
TOP_CF_PRODUCTS = 6000
CF_NEIGHBORS = 35
MAX_EVAL_USERS = 800
K = 10


def load_data():
    files = {n: RAW / n for n in ["orders.csv", "order_products__prior.csv", "order_products__train.csv", "products.csv", "aisles.csv", "departments.csv"]}
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        raise FileNotFoundError("Missing required CSV files: " + ", ".join(missing))
    orders = pd.read_csv(files["orders.csv"])
    prior = pd.read_csv(files["order_products__prior.csv"])
    target = pd.read_csv(files["order_products__train.csv"])
    products = pd.read_csv(files["products.csv"])
    aisles = pd.read_csv(files["aisles.csv"])
    depts = pd.read_csv(files["departments.csv"])
    return orders, prior, target, products, aisles, depts


def precision_recall_metrics(recs_by_user, truth_by_user, users, k=K, total_products=None, dept_by_pid=None):
    precisions, recalls, hits, ndcgs, diversities = [], [], [], [], []
    covered = set()
    for uid in users:
        actual = truth_by_user.get(uid, set())
        if not actual:
            continue
        recs = list(recs_by_user.get(uid, []))[:k]
        covered.update(recs)
        found = [p for p in recs if p in actual]
        precisions.append(len(found) / k)
        recalls.append(len(found) / len(actual))
        hits.append(1.0 if found else 0.0)
        dcg = sum(1.0 / math.log2(i + 2) for i, p in enumerate(recs) if p in actual)
        ideal = sum(1.0 / math.log2(i + 2) for i in range(min(len(actual), k)))
        ndcgs.append(dcg / ideal if ideal else 0.0)
        if dept_by_pid and recs:
            diversities.append(len({dept_by_pid.get(p, -1) for p in recs}) / len(recs))
        else:
            diversities.append(0.0)
    n = max(1, len(precisions))
    return {
        f"precision@{k}": float(np.mean(precisions)) if precisions else 0.0,
        f"recall@{k}": float(np.mean(recalls)) if recalls else 0.0,
        f"hit_rate@{k}": float(np.mean(hits)) if hits else 0.0,
        f"ndcg@{k}": float(np.mean(ndcgs)) if ndcgs else 0.0,
        "catalog_coverage": float(len(covered) / max(1, total_products or 1)),
        "avg_department_diversity": float(np.mean(diversities)) if diversities else 0.0,
        "evaluated_users": int(n),
    }


def top_from_scores(scores, excluded, k=K):
    if not scores:
        return []
    vals = [(pid, float(score)) for pid, score in scores.items() if pid not in excluded]
    vals.sort(key=lambda x: (-x[1], x[0]))
    return [pid for pid, _ in vals[:k]]


def main(max_eval_users=MAX_EVAL_USERS):
    started = time.time()
    orders, prior, target, products, aisles, depts = load_data()
    for name, df, cols in [
        ("orders", orders, ["order_id", "user_id", "eval_set"]),
        ("prior", prior, ["order_id", "product_id"]),
        ("train", target, ["order_id", "product_id"]),
        ("products", products, ["product_id", "product_name"]),
    ]:
        absent = [c for c in cols if c not in df.columns]
        if absent: raise ValueError(f"{name}.csv missing columns: {absent}")
    if prior.duplicated(["order_id", "product_id"]).any():
        warnings.warn("Duplicate order/product pairs found in prior transactions")
    if target.duplicated(["order_id", "product_id"]).any():
        warnings.warn("Duplicate order/product pairs found in training transactions")

    products = products.merge(aisles, on="aisle_id", how="left").merge(depts, on="department_id", how="left")
    products["aisle"] = products["aisle"].fillna("unknown aisle")
    products["department"] = products["department"].fillna("unknown department")
    products["product_name"] = products["product_name"].fillna("Unknown product")
    product_ids = set(products.product_id.astype(int))
    orders_idx = orders[["order_id", "user_id", "eval_set", "order_number"]].copy()

    observed_prior_orders = set(prior.order_id.astype(int).unique())
    listed_prior_orders = set(orders.loc[orders.eval_set.eq("prior"), "order_id"].astype(int).unique())
    pmeta = prior.merge(orders_idx[["order_id", "user_id", "order_number"]], on="order_id", how="inner")
    train_meta = target.merge(orders_idx[["order_id", "user_id"]], on="order_id", how="inner")
    users_with_prior = set(pmeta.user_id.astype(int).unique())
    train_users_with_history = sorted(set(train_meta.user_id.astype(int)) & users_with_prior)

    product_counts = prior.product_id.value_counts().to_dict()
    popular = sorted(((int(pid), int(cnt)) for pid, cnt in product_counts.items()), key=lambda x: (-x[1], x[0]))
    popular_ids = [pid for pid, _ in popular]

    user_prod = (pmeta.groupby(["user_id", "product_id"], as_index=False)
                 .agg(purchase_count=("order_id", "nunique"), last_order_number=("order_number", "max")))
    histories = defaultdict(list)
    for r in user_prod.itertuples(index=False):
        histories[int(r.user_id)].append((int(r.product_id), int(r.purchase_count), int(r.last_order_number)))
    for uid in histories:
        histories[uid].sort(key=lambda x: (-x[2], -x[1], x[0]))

    basket_items = prior.groupby("order_id").product_id.apply(lambda s: sorted(set(map(int, s.tolist()))))
    item_order_count = Counter()
    pair_order_count = Counter()
    for items in basket_items:
        item_order_count.update(items)
        if len(items) > 1:
            for a, b in itertools.combinations(items, 2):
                pair_order_count[(a, b)] += 1
    n_baskets = max(1, len(basket_items))
    assoc = defaultdict(list)
    for (a, b), count in pair_order_count.items():
        if count < 2: continue
        support = count / n_baskets
        conf_ab = count / max(1, item_order_count[a])
        conf_ba = count / max(1, item_order_count[b])
        lift_ab = conf_ab / max(1e-12, item_order_count[b] / n_baskets)
        lift_ba = conf_ba / max(1e-12, item_order_count[a] / n_baskets)
        assoc[a].append((b, conf_ab, lift_ab, support, count))
        assoc[b].append((a, conf_ba, lift_ba, support, count))
    assoc = {int(pid): [(int(q), float(c), float(l), float(s), int(n)) for q,c,l,s,n in sorted(rows, key=lambda z: (-z[2], -z[1], -z[4]))[:100]] for pid, rows in assoc.items()}

    cf_items = [int(pid) for pid, _ in popular[:TOP_CF_PRODUCTS]]
    cf_item_set = set(cf_items)
    item_user_count = Counter()
    pair_user_count = Counter()
    for uid, hist in histories.items():
        unique_items = sorted({pid for pid, _cnt, _last in hist if pid in cf_item_set})
        item_user_count.update(unique_items)
        for a, b in itertools.combinations(unique_items, 2):
            pair_user_count[(a, b)] += 1
    cf_neighbors = defaultdict(list)
    for (a, b), shared in pair_user_count.items():
        sim = shared / math.sqrt(max(1, item_user_count[a]) * max(1, item_user_count[b]))
        cf_neighbors[a].append((b, sim))
        cf_neighbors[b].append((a, sim))
    cf_neighbors = {int(pid): [(int(q), float(sc)) for q, sc in sorted(rows, key=lambda z: (-z[1], z[0]))[:CF_NEIGHBORS]] for pid, rows in cf_neighbors.items()}

    catalog = products.sort_values("product_id").reset_index(drop=True)
    text_corpus = (catalog.product_name.astype(str) + " " + catalog.aisle.astype(str) + " " + catalog.department.astype(str)).tolist()
    vectorizer = TfidfVectorizer(ngram_range=(1,2), min_df=1, max_features=60000, stop_words="english", sublinear_tf=True)
    tfidf = vectorizer.fit_transform(text_corpus).tocsr()
    pid_to_catalog_row = {int(pid): i for i, pid in enumerate(catalog.product_id.tolist())}
    content_neighbors = {}
    content_seed_ids = [pid for pid in popular_ids[:2500] if pid in pid_to_catalog_row]
    for start in range(0, len(content_seed_ids), 80):
        batch_ids = content_seed_ids[start:start+80]
        batch_rows = [pid_to_catalog_row[pid] for pid in batch_ids]
        sim_block = (tfidf[batch_rows] @ tfidf.T).tocsr()
        for local_i, pid in enumerate(batch_ids):
            begin, finish = sim_block.indptr[local_i], sim_block.indptr[local_i + 1]
            ix, sims = sim_block.indices[begin:finish], sim_block.data[begin:finish]
            keep = ix != batch_rows[local_i]
            ix, sims = ix[keep], sims[keep]
            if len(sims):
                take = min(20, len(sims))
                best = np.argpartition(sims, -take)[-take:]
                best = best[np.argsort(-sims[best])]
                content_neighbors[int(pid)] = [(int(catalog.iloc[int(ix[j])].product_id), float(sims[j])) for j in best if sims[j] > 0]
        del sim_block

    truth = defaultdict(set)
    for r in train_meta.itertuples(index=False):
        truth[int(r.user_id)].add(int(r.product_id))
    eligible = [u for u in train_users_with_history if truth.get(u)]
    rng = np.random.default_rng(RANDOM_SEED)
    if len(eligible) > max_eval_users:
        eligible = sorted(rng.choice(np.asarray(eligible), size=max_eval_users, replace=False).tolist())
    dept_by_pid = {int(r.product_id): int(r.department_id) for r in catalog.itertuples(index=False)}
    all_pid_count = len(product_ids)

    def recommend_user(uid, strategy, k=K):
        hist = histories.get(int(uid), [])
        excluded = {pid for pid, _, _ in hist}
        scores = defaultdict(float)
        if strategy == "popularity":
            return [p for p in popular_ids if p not in excluded][:k]
        if strategy in ("collaborative_filtering", "hybrid", "content_based"):
            for pid, count, last_n in hist[:60]:
                w = (1.0 + math.log1p(count)) * (0.65 + 0.35 * (last_n / max(1, max((x[2] for x in hist), default=1))))
                if strategy != "content_based":
                    for q, sim in cf_neighbors.get(pid, []):
                        if q not in excluded: scores[q] += w * sim
                if strategy != "collaborative_filtering":
                    for q, sim in content_neighbors.get(pid, []):
                        if q not in excluded: scores[q] += w * sim * 0.65
        if strategy in ("association_rules", "hybrid"):
            latest = max((x[2] for x in hist), default=0)
            seed_items = [pid for pid, _cnt, lastn in hist if lastn == latest][:50]
            for pid in seed_items:
                for q, conf, lift, _sup, _cnt in assoc.get(pid, []):
                    if q not in excluded: scores[q] += conf * min(lift, 5.0)
        if strategy == "hybrid":
            maxscore = max(scores.values(), default=1.0)
            if maxscore > 0:
                for pid in list(scores): scores[pid] /= maxscore
            for rank, pid in enumerate(popular_ids[:500]):
                if pid not in excluded: scores[pid] += 0.10 / (rank + 1)
        rec = top_from_scores(scores, excluded, k)
        if len(rec) < k:
            rec += [p for p in popular_ids if p not in excluded and p not in rec][:k-len(rec)]
        return rec[:k]

    eval_rows = []
    strategies = ["popularity", "collaborative_filtering", "association_rules", "content_based", "hybrid"]
    for strategy in strategies:
        t0 = time.time(); recs_map = {}
        for uid in eligible:
            recs_map[uid] = recommend_user(uid, strategy, K)
        elapsed = time.time() - t0
        metrics = precision_recall_metrics(recs_map, truth, eligible, K, all_pid_count, dept_by_pid)
        metrics.update({"model": strategy, "evaluation_seconds": round(elapsed, 3), "avg_inference_ms_per_user": round(elapsed * 1000 / max(1, len(eligible)), 4)})
        eval_rows.append(metrics)
        print(f"Evaluated {strategy}: NDCG@10={metrics['ndcg@10']:.5f}, Recall@10={metrics['recall@10']:.5f}")

    eval_df = pd.DataFrame(eval_rows)
    primary_metric = "ndcg@10"
    best_model = str(eval_df.sort_values([primary_metric, "recall@10"], ascending=False).iloc[0].model)
    eval_df["selected"] = eval_df.model.eq(best_model)
    eval_df.to_csv(ART / "model_evaluation.csv", index=False)

    product_meta = {}
    for r in catalog.itertuples(index=False):
        product_meta[int(r.product_id)] = {
            "product_id": int(r.product_id), "product_name": str(r.product_name),
            "aisle_id": int(r.aisle_id), "aisle": str(r.aisle),
            "department_id": int(r.department_id), "department": str(r.department),
            "purchase_count": int(product_counts.get(int(r.product_id), 0)),
        }
    metadata = {
        "dataset": "Instacart Market Basket Analysis (user-supplied CSV subset)",
        "training_data_source": "order_products__prior.csv joined to orders.csv",
        "target_data_source": "order_products__train.csv joined to orders.csv",
        "built_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "orders_rows": int(len(orders)), "prior_rows": int(len(prior)), "train_rows": int(len(target)),
        "products_rows": int(len(products)), "aisles_rows": int(len(aisles)), "departments_rows": int(len(depts)),
        "orders_listed_prior": int(len(listed_prior_orders)), "prior_orders_observed": int(len(observed_prior_orders)),
        "prior_order_coverage": float(len(observed_prior_orders) / max(1, len(listed_prior_orders))),
        "users_in_observed_prior": int(len(users_with_prior)),
        "train_users_total": int(train_meta.user_id.nunique()),
        "train_users_with_observed_history": int(len(train_users_with_history)),
        "evaluation_users": int(len(eligible)), "evaluation_protocol": "next-basket holdout: train-set basket as target; only users with observed prior-file history; prior transactions only for model fit",
        "evaluation_limitations": "The supplied prior CSV contains a subset of prior orders relative to orders.csv. User histories can be incomplete. Results are conditional on customers with observed prior transactions and should not be generalized to full Instacart coverage.",
        "primary_metric": primary_metric, "selected_model": best_model,
        "training_seconds": round(time.time() - started, 3),
    }
    print("Prepared training metadata", flush=True)
    (ART / "metadata.json").write_text(json.dumps(metadata, indent=2))
    print("Saved metadata", flush=True)
    (ART / "product_catalog.json").write_text(json.dumps(product_meta, separators=(",", ":")))
    print("Saved product catalog", flush=True)
    (ART / "popular.json").write_text(json.dumps(popular, separators=(",", ":")))
    print("Saved popularity", flush=True)
    with (ART / "user_history.json").open("w") as f:
        json.dump({str(uid): h for uid, h in histories.items()}, f, separators=(",", ":"))
    print("Saved user histories", flush=True)
    (ART / "association_rules.json").write_text(json.dumps(assoc, separators=(",", ":")))
    print("Saved association rules", flush=True)
    (ART / "cf_neighbors.json").write_text(json.dumps(cf_neighbors, separators=(",", ":")))
    print("Saved CF neighbors", flush=True)
    (ART / "content_neighbors.json").write_text(json.dumps(content_neighbors, separators=(",", ":")))
    print("Saved content neighbors", flush=True)
    dept_counts = prior.merge(products[["product_id", "department"]], on="product_id", how="left").groupby("department").size().sort_values(ascending=False)
    dept_counts.rename("purchase_lines").to_csv(ART / "department_purchase_counts.csv")
    popular_df = pd.DataFrame([{"product_id": pid, "product_name": product_meta[pid]["product_name"], "department": product_meta[pid]["department"], "purchase_count": cnt} for pid,cnt in popular[:100]])
    popular_df.to_csv(ART / "top_100_products.csv", index=False)
    sample_users = sorted(list(histories))[:25]
    sample_rows=[]
    for uid in sample_users:
        for pid in recommend_user(uid, best_model, K):
            sample_rows.append({"user_id": uid, "product_id": pid, "product_name": product_meta[pid]["product_name"], "strategy": best_model})
    pd.DataFrame(sample_rows).to_csv(ART / "sample_recommendations.csv", index=False)
    print("Saved sample recommendations", flush=True)
    print("\nTraining complete")
    print(json.dumps(metadata, indent=2))
    print("Artifacts:", ART)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-eval-users", type=int, default=MAX_EVAL_USERS)
    args = parser.parse_args()
    main(args.max_eval_users)
