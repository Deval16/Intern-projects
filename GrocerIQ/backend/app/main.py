from __future__ import annotations
import json, os, sqlite3, time
from collections import defaultdict
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BASE = Path(__file__).resolve().parents[1]
ART = Path(os.getenv("ARTIFACT_DIR", str(BASE / "artifacts")))
DB_PATH = Path(os.getenv("APP_DB_PATH", str(BASE / "data" / "app.sqlite3")))


def read_json(name: str):
    path = ART / name
    if not path.exists():
        raise RuntimeError(f"Missing model artifact: {path}. Run python train.py first.")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

metadata = read_json("metadata.json")
PRODUCTS = {int(k): v for k, v in read_json("product_catalog.json").items()}
POPULAR = [(int(pid), int(count)) for pid, count in read_json("popular.json")]
USER_HISTORY = {int(k): [(int(a), int(b), int(c)) for a,b,c in v] for k,v in read_json("user_history.json").items()}
ASSOCIATIONS = {int(k): [(int(a), float(b), float(c), float(d), int(e)) for a,b,c,d,e in v] for k,v in read_json("association_rules.json").items()}
CF_NEIGHBORS = {int(k): [(int(a), float(b)) for a,b in v] for k,v in read_json("cf_neighbors.json").items()}
CONTENT_NEIGHBORS = {int(k): [(int(a), float(b)) for a,b in v] for k,v in read_json("content_neighbors.json").items()}
MODEL_EVAL = pd.read_csv(ART / "model_evaluation.csv").replace({np.nan: None}).to_dict(orient="records")
POPULAR_IDS = [pid for pid, _ in POPULAR]
DEPT_COUNTS = {}
_dept_path = ART / "department_purchase_counts.csv"
if _dept_path.exists():
    _d = pd.read_csv(_dept_path)
    if len(_d.columns) >= 2:
        DEPT_COUNTS = {str(r.iloc[0]): int(r.iloc[1]) for _, r in _d.iterrows()}

_catalog_frame = pd.DataFrame(list(PRODUCTS.values())).sort_values("product_id")
_corpus = (_catalog_frame.product_name.astype(str) + " " + _catalog_frame.aisle.astype(str) + " " + _catalog_frame.department.astype(str)).tolist()
CONTENT_VECTOR = TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=60000, stop_words="english", sublinear_tf=True)
CONTENT_MATRIX = CONTENT_VECTOR.fit_transform(_corpus).tocsr()
CATALOG_IDS = [int(x) for x in _catalog_frame.product_id.tolist()]
PID_TO_ROW = {pid: i for i, pid in enumerate(CATALOG_IDS)}

app = FastAPI(title="GrocerIQ Recommendation API", version="1.0.0", description="Personalized grocery recommendations trained on the supplied Instacart transaction subset.")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, product_id INTEGER NOT NULL,
            action TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        con.commit()

init_db()


class BasketRequest(BaseModel):
    product_ids: list[int] = Field(default_factory=list, max_length=100)
    limit: int = Field(default=10, ge=1, le=50)
    strategy: Literal["association_rules", "collaborative_filtering", "content_based", "hybrid"] = "hybrid"

class CustomRecommendationRequest(BaseModel):
    user_id: int | None = None
    product_ids: list[int] = Field(default_factory=list, max_length=100)
    strategy: Literal["popularity", "collaborative_filtering", "association_rules", "content_based", "hybrid"] = "hybrid"
    limit: int = Field(default=10, ge=1, le=50)

class FeedbackRequest(BaseModel):
    user_id: int | None = None
    product_id: int
    action: Literal["like", "dislike", "add_to_basket", "remove_from_basket", "purchase_intent"]


def product_payload(pid: int, score: float | None = None, reason: str | None = None):
    item = PRODUCTS.get(int(pid))
    if not item: return None
    data = dict(item)
    if score is not None: data["score"] = round(float(score), 5)
    if reason: data["reason"] = reason
    return data


def _fallback_popularity(excluded: set[int], limit: int):
    return [(pid, float(1 / (rank + 1)), "Popular among observed purchases") for rank, pid in enumerate(POPULAR_IDS) if pid not in excluded][:limit]


def _content_for_product(pid: int, limit: int = 20):
    cached = CONTENT_NEIGHBORS.get(pid)
    if cached: return cached[:limit]
    row = PID_TO_ROW.get(pid)
    if row is None: return []
    sims = (CONTENT_MATRIX[row] @ CONTENT_MATRIX.T).tocsr()
    sims.eliminate_zeros()
    pairs = [(int(CATALOG_IDS[j]), float(v)) for j, v in zip(sims.indices, sims.data) if int(CATALOG_IDS[j]) != pid]
    pairs.sort(key=lambda x: (-x[1], x[0]))
    return pairs[:limit]


def recommend_user(user_id: int, strategy: str = "hybrid", limit: int = 10):
    hist = USER_HISTORY.get(int(user_id))
    if not hist:
        return _fallback_popularity(set(), limit), "No observed purchase history is available in the uploaded prior file; showing popularity-based cold-start recommendations."
    excluded = {pid for pid, _cnt, _last in hist}
    scores, reasons = defaultdict(float), defaultdict(set)
    max_order = max((last for _pid, _cnt, last in hist), default=1)
    if strategy == "popularity":
        return _fallback_popularity(excluded, limit), "Ranked by purchase-line frequency in the observed prior transactions."
    if strategy in ("collaborative_filtering", "hybrid"):
        for pid, count, last in hist[:80]:
            weight = (1 + np.log1p(count)) * (0.65 + 0.35 * last / max(1, max_order))
            for candidate, sim in CF_NEIGHBORS.get(pid, []):
                if candidate not in excluded:
                    scores[candidate] += float(weight * sim)
                    reasons[candidate].add("Frequently purchased by customers with overlapping product histories")
    if strategy in ("association_rules", "hybrid"):
        latest_items = [pid for pid, _cnt, last in hist if last == max_order][:50]
        for pid in latest_items:
            for candidate, confidence, lift, support, _count in ASSOCIATIONS.get(pid, []):
                if candidate not in excluded:
                    scores[candidate] += confidence * min(lift, 5.0)
                    reasons[candidate].add(f"Often bought with {PRODUCTS.get(pid, {}).get('product_name', 'another basket item')}")
    if strategy in ("content_based", "hybrid"):
        for pid, count, last in hist[:40]:
            weight = (1 + np.log1p(count)) * (0.65 + 0.35 * last / max(1, max_order))
            content_weight = 0.65 if strategy == "hybrid" else 1.0
            for candidate, sim in _content_for_product(pid, 20):
                if candidate not in excluded:
                    scores[candidate] += float(weight * sim * content_weight)
                    reasons[candidate].add(f"Similar product information and category to {PRODUCTS.get(pid, {}).get('product_name', 'a past purchase')}")
    if strategy == "hybrid":
        maximum = max(scores.values(), default=1.0)
        if maximum > 0:
            for pid in list(scores): scores[pid] /= maximum
        for rank, pid in enumerate(POPULAR_IDS[:500]):
            if pid not in excluded: scores[pid] += 0.10 / (rank + 1)
    ranked = sorted(((pid, val) for pid, val in scores.items() if pid not in excluded), key=lambda x: (-x[1], x[0]))
    result = [(pid, score, "; ".join(sorted(reasons.get(pid, set()))) or "Generated from the selected recommendation strategy") for pid, score in ranked[:limit]]
    if len(result) < limit:
        already = {pid for pid, _, _ in result}
        result += _fallback_popularity(excluded | already, limit - len(result))
    return result[:limit], "Recommendations use only the customer history visible in the supplied prior transaction file."


def recommend_basket(product_ids: list[int], strategy: str, limit: int):
    if not product_ids:
        return _fallback_popularity(set(), limit), "Your basket is empty. Start with popular products, then add items to receive complementary recommendations."
    unknown = [pid for pid in product_ids if pid not in PRODUCTS]
    if unknown: raise HTTPException(status_code=404, detail=f"Unknown product IDs: {unknown[:10]}")
    excluded = set(product_ids)
    scores, reasons = defaultdict(float), defaultdict(set)
    for pid in product_ids:
        if strategy in ("association_rules", "hybrid"):
            for candidate, confidence, lift, support, count in ASSOCIATIONS.get(pid, []):
                if candidate not in excluded:
                    scores[candidate] += confidence * min(lift, 5.0)
                    reasons[candidate].add(f"Frequently bought with {PRODUCTS[pid]['product_name']}")
        if strategy in ("collaborative_filtering", "hybrid"):
            for candidate, sim in CF_NEIGHBORS.get(pid, []):
                if candidate not in excluded:
                    scores[candidate] += sim
                    reasons[candidate].add("Co-purchased across customer histories")
        if strategy in ("content_based", "hybrid"):
            for candidate, sim in _content_for_product(pid, 15):
                if candidate not in excluded:
                    scores[candidate] += sim * (0.5 if strategy == "hybrid" else 1.0)
                    reasons[candidate].add(f"Similar product information and category to {PRODUCTS[pid]['product_name']}")
    if strategy == "hybrid":
        maxv = max(scores.values(), default=1.0)
        if maxv > 0:
            for pid in list(scores): scores[pid] /= maxv
        for rank, pid in enumerate(POPULAR_IDS[:500]):
            if pid not in excluded: scores[pid] += 0.05 / (rank + 1)
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    recs = [(pid, score, "; ".join(sorted(reasons[pid]))) for pid, score in ranked[:limit]]
    if len(recs) < limit:
        recs += _fallback_popularity(excluded | {pid for pid,_,_ in recs}, limit - len(recs))
    return recs[:limit], "Complementary products are inferred from historical co-purchase patterns, not live stock or price data."


@app.get("/")
def root():
    return {"name": "GrocerIQ Recommendation API", "version": "1.0.0", "docs": "/docs", "health": "/health"}

@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": True, "products_loaded": len(PRODUCTS), "customers_with_observed_history": len(USER_HISTORY), "selected_model": metadata.get("selected_model")}

@app.get("/analytics/overview")
def analytics_overview():
    return {
        "project_name": "GrocerIQ", "dataset": metadata.get("dataset"),
        "customers_in_observed_prior": metadata.get("users_in_observed_prior"),
        "products": len(PRODUCTS), "prior_purchase_lines": metadata.get("prior_rows"),
        "prior_orders_observed": metadata.get("prior_orders_observed"),
        "orders_listed_prior": metadata.get("orders_listed_prior"),
        "prior_order_coverage_pct": round(metadata.get("prior_order_coverage", 0) * 100, 2),
        "train_users_total": metadata.get("train_users_total"),
        "train_users_with_observed_history": metadata.get("train_users_with_observed_history"),
        "evaluation_users": metadata.get("evaluation_users"), "selected_model": metadata.get("selected_model"),
        "primary_metric": metadata.get("primary_metric"), "evaluation_protocol": metadata.get("evaluation_protocol"),
        "evaluation_limitations": metadata.get("evaluation_limitations"),
        "top_products": [product_payload(pid) | {"purchase_count": cnt} for pid, cnt in POPULAR[:12]],
        "department_purchase_counts": DEPT_COUNTS,
    }

@app.get("/models")
def models():
    return {"selected_model": metadata.get("selected_model"), "primary_metric": metadata.get("primary_metric"), "training_seconds": metadata.get("training_seconds"), "evaluation_users": metadata.get("evaluation_users"), "results": MODEL_EVAL}

@app.get("/products")
def products(q: str | None = None, department: str | None = None, limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)):
    rows = list(PRODUCTS.values())
    if q:
        needle = q.strip().lower()
        rows = [r for r in rows if needle in r["product_name"].lower() or needle in r["aisle"].lower() or needle in r["department"].lower()]
    if department: rows = [r for r in rows if r["department"].lower() == department.lower()]
    rows.sort(key=lambda r: (-r.get("purchase_count", 0), r["product_name"]))
    return {"total": len(rows), "items": rows[offset:offset+limit]}

@app.get("/products/{product_id}")
def product_detail(product_id: int):
    item = product_payload(product_id)
    if not item: raise HTTPException(status_code=404, detail="Product not found")
    similar = [(pid, score) for pid, score in _content_for_product(product_id, 8)]
    item["similar_products"] = [product_payload(pid, score, "Similar product name, aisle or department") for pid, score in similar]
    return item

@app.get("/users")
def users(limit: int = Query(50, ge=1, le=200), q: str | None = None):
    ids = sorted(USER_HISTORY)
    if q and q.isdigit(): ids = [int(q)] if int(q) in USER_HISTORY else []
    return {"total_observed_customers": len(USER_HISTORY), "items": [{"user_id": uid, "observed_products": len(USER_HISTORY[uid])} for uid in ids[:limit]]}

@app.get("/recommendations/popular")
def popular_recommendations(limit: int = Query(20, ge=1, le=50)):
    return {"strategy": "popularity", "items": [product_payload(pid, count, "High purchase frequency in observed prior transactions") for pid,count in POPULAR[:limit]]}

@app.get("/recommendations/{user_id}")
def user_recommendations(user_id: int, strategy: Literal["popularity", "collaborative_filtering", "association_rules", "content_based", "hybrid"] = "hybrid", limit: int = Query(10, ge=1, le=50)):
    recs, note = recommend_user(user_id, strategy, limit)
    return {"user_id": user_id, "strategy": strategy, "note": note, "has_observed_history": user_id in USER_HISTORY, "items": [product_payload(pid, score, reason) for pid,score,reason in recs]}

@app.post("/recommendations/basket")
def basket_recommendations(request: BasketRequest):
    recs, note = recommend_basket(request.product_ids, request.strategy, request.limit)
    return {"strategy": request.strategy, "basket": [product_payload(pid) for pid in request.product_ids if pid in PRODUCTS], "note": note, "items": [product_payload(pid, score, reason) for pid,score,reason in recs]}

@app.post("/recommendations/custom")
def custom_recommendations(request: CustomRecommendationRequest):
    if request.user_id is not None and request.user_id in USER_HISTORY and not request.product_ids:
        recs, note = recommend_user(request.user_id, request.strategy, request.limit)
    else:
        if request.strategy == "popularity":
            recs, note = _fallback_popularity(set(request.product_ids), request.limit), "Ranked by historical purchase frequency; basket items are excluded."
        else:
            recs, note = recommend_basket(request.product_ids, request.strategy, request.limit)
        if request.user_id is not None and request.user_id not in USER_HISTORY:
            note = "No observed user history was found in the uploaded prior file. " + note
    return {"strategy": request.strategy, "note": note, "items": [product_payload(pid, score, reason) for pid,score,reason in recs]}

@app.get("/explain/{user_id}/{product_id}")
def explain(user_id: int, product_id: int):
    if product_id not in PRODUCTS: raise HTTPException(status_code=404, detail="Product not found")
    hist = USER_HISTORY.get(user_id, [])
    history_ids = {p for p,_,_ in hist}
    cf_seeds = [seed for seed in history_ids if any(q == product_id for q,_ in CF_NEIGHBORS.get(seed, []))]
    assoc_seeds = [seed for seed in history_ids if any(q == product_id for q,*_ in ASSOCIATIONS.get(seed, []))]
    reasons = []
    for seed in cf_seeds[:3]:
        reasons.append({"signal": "collaborative_filtering", "because": f"Customers with overlapping purchase histories also purchased {PRODUCTS[product_id]['product_name']}", "related_product": PRODUCTS[seed]["product_name"]})
    for seed in assoc_seeds[:3]:
        reasons.append({"signal": "association_rules", "because": "The products were observed together in grocery baskets", "related_product": PRODUCTS[seed]["product_name"]})
    if not reasons and product_id in POPULAR_IDS[:100]:
        reasons.append({"signal": "popularity", "because": "This product is among the most frequently purchased items in the observed transaction subset."})
    return {"user_id": user_id, "product": product_payload(product_id), "explanations": reasons, "note": "Explanations are derived from observed co-purchase signals; they are not causal claims."}

@app.post("/feedback")
def feedback(request: FeedbackRequest):
    if request.product_id not in PRODUCTS: raise HTTPException(status_code=404, detail="Product not found")
    with sqlite3.connect(DB_PATH) as con:
        cur = con.execute("INSERT INTO feedback(user_id, product_id, action) VALUES (?, ?, ?)", (request.user_id, request.product_id, request.action))
        con.commit()
        return {"saved": True, "feedback_id": cur.lastrowid, "action": request.action}

@app.get("/feedback/summary")
def feedback_summary():
    with sqlite3.connect(DB_PATH) as con:
        rows = con.execute("SELECT action, COUNT(*) FROM feedback GROUP BY action").fetchall()
    return {"counts": {action: count for action, count in rows}}

@app.get("/analytics/departments")
def department_analytics():
    return {"items": [{"department": k, "purchase_lines": v} for k,v in sorted(DEPT_COUNTS.items(), key=lambda x: -x[1])]}
