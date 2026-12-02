from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from collections import defaultdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parents[1]
ART = Path(os.getenv("ARTIFACT_DIR", str(BASE / "artifacts")))
STORE_PATH = Path(os.getenv("ARTIFACT_STORE_PATH", str(ART / "artifact_store.sqlite3")))
FEEDBACK_DB = Path(os.getenv("APP_DB_PATH", "/tmp/groceriq-feedback.sqlite3"))

if not STORE_PATH.is_file():
    raise RuntimeError(f"Missing trained SQLite model store: {STORE_PATH}")

@contextmanager
def db():
    connection = sqlite3.connect(f"file:{STORE_PATH.resolve()}?mode=ro", uri=True, timeout=20)
    try:
        yield connection
    finally:
        connection.close()

def load_metadata():
    with db() as con:
        return {k: json.loads(v) for k,v in con.execute("SELECT key,value FROM metadata")}

META = load_metadata()
with db() as con:
    POPULAR = [(int(p), int(n)) for p,n in con.execute("SELECT product_id,purchase_count FROM popularity ORDER BY rank")]
    EVALUATION = []
    for name,payload in con.execute("SELECT model,metrics_json FROM model_evaluation ORDER BY model"):
        metrics=json.loads(payload); metrics["model"]=name; EVALUATION.append(metrics)
    DEPARTMENTS = {str(n):int(c) for n,c in con.execute("SELECT department,purchase_lines FROM department_counts")}
    PRODUCT_COUNT = int(con.execute("SELECT COUNT(*) FROM products").fetchone()[0])
    USER_COUNT = int(con.execute("SELECT COUNT(DISTINCT user_id) FROM user_history").fetchone()[0])

POPULAR_IDS=[p for p,_ in POPULAR]
POPULAR_RANK={p:i for i,(p,_) in enumerate(POPULAR)}

app=FastAPI(title="GrocerIQ Recommendation API",version="1.1.0",
            description="Memory-efficient grocery recommendations using precomputed SQLite model artifacts.")
origins=[x.strip() for x in os.getenv("CORS_ORIGINS","*").split(",") if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=False,
                   allow_methods=["*"],allow_headers=["*"])

def init_feedback():
    FEEDBACK_DB.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(FEEDBACK_DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS feedback(
        id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,product_id INTEGER NOT NULL,
        action TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        con.commit()
init_feedback()

class BasketRequest(BaseModel):
    product_ids:list[int]=Field(default_factory=list,max_length=100)
    limit:int=Field(default=10,ge=1,le=50)
    strategy:Literal["association_rules","collaborative_filtering","content_based","hybrid"]="hybrid"
class CustomRequest(BaseModel):
    user_id:int|None=None
    product_ids:list[int]=Field(default_factory=list,max_length=100)
    limit:int=Field(default=10,ge=1,le=50)
    strategy:Literal["popularity","association_rules","collaborative_filtering","content_based","hybrid"]="hybrid"
class FeedbackRequest(BaseModel):
    user_id:int|None=None
    product_id:int
    action:Literal["like","dislike","add_to_basket","remove_from_basket","purchase_intent"]

def get_product(pid:int,con=None):
    # Use the connection supplied by callers when present. Otherwise, open
    # and close a connection through the db() context manager.
    if con is None:
        with db() as connection:
            return get_product(pid, connection)
    row=con.execute("""SELECT product_id,product_name,aisle_id,aisle,department_id,department,purchase_count
                       FROM products WHERE product_id=?""",(int(pid),)).fetchone()
    if not row:return None
    return {"product_id":int(row[0]),"product_name":row[1],"aisle_id":int(row[2] or 0),
            "aisle":row[3] or "unknown aisle","department_id":int(row[4] or 0),
            "department":row[5] or "unknown department","purchase_count":int(row[6] or 0)}

def payload(items):
    result=[]
    with db() as con:
        for pid,score,reason in items:
            product=get_product(pid,con)
            if product:
                product["score"]=round(float(score),5)
                product["reason"]=reason
                result.append(product)
    return result

def popularity_fallback(excluded:set[int],limit:int):
    return [(pid,1.0/(rank+1),"Popular among observed purchases")
            for rank,pid in enumerate(POPULAR_IDS) if pid not in excluded][:limit]

def user_history(con,uid:int):
    return [(int(p),int(c),int(last)) for p,c,last in con.execute(
        """SELECT product_id,purchase_count,last_order_number FROM user_history WHERE user_id=?
           ORDER BY last_order_number DESC,purchase_count DESC,product_id""",(int(uid),))]

def neighbors(con,table:str,pid:int,limit:int):
    allowed={"association_rules","cf_neighbors","content_neighbors"}
    if table not in allowed:raise ValueError("Unsupported model table")
    if table=="association_rules":
        return [(int(a),float(b),float(c),float(d),int(e)) for a,b,c,d,e in con.execute(
            "SELECT target_product,confidence,lift,support,pair_count FROM association_rules WHERE source_product=? ORDER BY lift DESC,confidence DESC LIMIT ?",
            (int(pid),int(limit)))]
    return [(int(a),float(b)) for a,b in con.execute(
        f"SELECT target_product,similarity FROM {table} WHERE source_product=? ORDER BY similarity DESC LIMIT ?",
        (int(pid),int(limit)))]

def recommend_user(uid:int,strategy:str,limit:int):
    from math import log1p
    with db() as con:
        hist=user_history(con,uid)
        if not hist:return popularity_fallback(set(),limit),"No observed purchase history is available; showing popularity-based fallback recommendations."
        excluded={p for p,_,_ in hist}
        if strategy=="popularity":return popularity_fallback(excluded,limit),"Ranked by observed prior purchase frequency."
        scores=defaultdict(float); reasons=defaultdict(set)
        max_order=max((last for _,_,last in hist),default=1)
        if strategy in ("collaborative_filtering","hybrid"):
            for pid,count,last in hist[:80]:
                weight=(1+log1p(count))*(0.65+0.35*last/max(1,max_order))
                for candidate,sim in neighbors(con,"cf_neighbors",pid,35):
                    if candidate not in excluded:
                        scores[candidate]+=weight*sim
                        reasons[candidate].add("Frequently purchased by customers with overlapping product histories")
        if strategy in ("association_rules","hybrid"):
            for pid,_,last in [x for x in hist if x[2]==max_order][:50]:
                for candidate,confidence,lift,_support,_count in neighbors(con,"association_rules",pid,25):
                    if candidate not in excluded:
                        scores[candidate]+=confidence*min(lift,5.0)
                        seed=get_product(pid,con)
                        reasons[candidate].add(f"Often bought with {seed['product_name'] if seed else 'another basket item'}")
        if strategy in ("content_based","hybrid"):
            for pid,count,last in hist[:40]:
                weight=(1+log1p(count))*(0.65+0.35*last/max(1,max_order))
                for candidate,sim in neighbors(con,"content_neighbors",pid,20):
                    if candidate not in excluded:
                        scores[candidate]+=weight*sim*(0.65 if strategy=="hybrid" else 1.0)
                        seed=get_product(pid,con)
                        reasons[candidate].add(f"Similar to {seed['product_name'] if seed else 'a past purchase'}")
        if strategy=="hybrid":
            maximum=max(scores.values(),default=1.0)
            if maximum>0:scores=defaultdict(float,{p:s/maximum for p,s in scores.items()})
            for rank,pid in enumerate(POPULAR_IDS[:500]):
                if pid not in excluded:scores[pid]+=0.10/(rank+1)
        ranked=sorted(((p,s) for p,s in scores.items() if p not in excluded),key=lambda x:(-x[1],x[0]))
        result=[(p,s,"; ".join(sorted(reasons.get(p,set()))) or "Generated by selected strategy") for p,s in ranked[:limit]]
        if len(result)<limit:
            already={p for p,_,_ in result}
            result.extend(popularity_fallback(excluded|already,limit-len(result)))
        return result[:limit],"Recommendations use only observed prior purchase history."

def recommend_basket(product_ids:list[int],strategy:str,limit:int):
    """Recommend cross-aisle basket complements from observed co-purchase rules.

    Content similarity and popularity are intentionally excluded here: those
    strategies tend to suggest another variant of the selected product rather
    than a useful basket complement (for example, more spaghetti instead of sauce).
    """
    from math import log1p
    if not product_ids:return [],"Add a product to your basket to see complementary suggestions."
    with db() as con:
        unknown=[pid for pid in product_ids if get_product(pid,con) is None]
        if unknown:raise HTTPException(status_code=404,detail=f"Unknown product IDs: {unknown[:10]}")
        excluded=set(product_ids)
        seed_products={pid:get_product(pid,con) for pid in product_ids}
        seed_aisles={int(item["aisle_id"]) for item in seed_products.values() if item}
        scores=defaultdict(float); reasons=defaultdict(set)
        for pid,seed in seed_products.items():
            if not seed: continue
            # Read a wider candidate set so cross-aisle complements aren't crowded
            # out by same-aisle substitutes at the top of the association ranking.
            for candidate,confidence,lift,support,pair_count in neighbors(con,"association_rules",pid,100):
                if candidate in excluded: continue
                item=get_product(candidate,con)
                if not item: continue
                # Same-aisle products are alternatives, not basket complements.
                if int(item["aisle_id"]) in seed_aisles: continue
                # Prefer reliable pairs with both meaningful lift and observed count.
                score=confidence*min(lift,5.0)*log1p(max(pair_count,1))
                scores[candidate]+=score
                reasons[candidate].add(
                    f"Bought together with {seed['product_name']} in {pair_count:,} observed baskets"
                )
        ranked=sorted(scores.items(),key=lambda x:(-x[1],x[0]))
        result=[(pid,score,"; ".join(sorted(reasons[pid]))) for pid,score in ranked[:limit]]
        note=("Ranked by historical cross-aisle co-purchase patterns. Similar products in the same aisle are filtered out; "
              "this is not live inventory or a guarantee of availability.")
        if not result:
            note=("No strong cross-aisle co-purchase matches were found for this basket in the observed transaction sample. "
                  "Try adding another product; no unrelated popular items have been substituted.")
        return result,note

@app.get("/")
def root():return {"name":"GrocerIQ Recommendation API","version":app.version,"docs":"/docs","health":"/health"}
@app.get("/health")
def health():return {"status":"ok","model_loaded":True,"products_loaded":PRODUCT_COUNT,
                     "customers_with_observed_history":USER_COUNT,"selected_model":META.get("selected_model"),"artifact_store":"sqlite"}
@app.get("/analytics/overview")
def analytics_overview():
    with db() as con:
        top=con.execute("SELECT product_id,purchase_count FROM popularity ORDER BY rank LIMIT 12").fetchall()
        top_products=[]
        for pid,count in top:
            item=get_product(pid,con)
            if item:item["purchase_count"]=int(count);top_products.append(item)
    return {"project_name":"GrocerIQ","dataset":META.get("dataset"),
        "customers_in_observed_prior":META.get("users_in_observed_prior"),"products":PRODUCT_COUNT,
        "prior_purchase_lines":META.get("prior_rows"),"prior_orders_observed":META.get("prior_orders_observed"),
        "orders_listed_prior":META.get("orders_listed_prior"),
        "prior_order_coverage_pct":round(META.get("prior_order_coverage",0)*100,2),
        "train_users_total":META.get("train_users_total"),
        "train_users_with_observed_history":META.get("train_users_with_observed_history"),
        "evaluation_users":META.get("evaluation_users"),"selected_model":META.get("selected_model"),
        "primary_metric":META.get("primary_metric"),"evaluation_protocol":META.get("evaluation_protocol"),
        "evaluation_limitations":META.get("evaluation_limitations"),"top_products":top_products,
        "department_purchase_counts":DEPARTMENTS}
@app.get("/models")
def models():return {"selected_model":META.get("selected_model"),"primary_metric":META.get("primary_metric"),
                    "training_seconds":META.get("training_seconds"),"evaluation_users":META.get("evaluation_users"),"results":EVALUATION}
@app.get("/products")
def products(q:str|None=None,department:str|None=None,limit:int=Query(30,ge=1,le=100),offset:int=Query(0,ge=0)):
    where=[];params=[]
    if q and q.strip():
        term=f"%{q.strip()}%";where.append("(product_name LIKE ? OR aisle LIKE ? OR department LIKE ?)");params += [term,term,term]
    if department:where.append("LOWER(department)=LOWER(?)");params.append(department)
    clause=(" WHERE "+" AND ".join(where)) if where else ""
    with db() as con:
        total=int(con.execute("SELECT COUNT(*) FROM products"+clause,params).fetchone()[0])
        rows=con.execute("SELECT product_id,product_name,aisle_id,aisle,department_id,department,purchase_count FROM products"+clause+" ORDER BY purchase_count DESC,product_name LIMIT ? OFFSET ?",[*params,limit,offset]).fetchall()
    return {"total":total,"items":[{"product_id":int(r[0]),"product_name":r[1],"aisle_id":int(r[2] or 0),"aisle":r[3],
        "department_id":int(r[4] or 0),"department":r[5],"purchase_count":int(r[6] or 0)} for r in rows]}
@app.get("/products/{product_id}")
def product_detail(product_id:int):
    with db() as con:
        item=get_product(product_id,con)
        if not item:raise HTTPException(status_code=404,detail="Product not found")
        item["similar_products"]=[{**(get_product(pid,con) or {}),"score":score,"reason":"Similar product name, aisle or department"}
                                  for pid,score in neighbors(con,"content_neighbors",product_id,8)]
    return item
@app.get("/users")
def users(limit:int=Query(50,ge=1,le=200),q:str|None=None):
    with db() as con:
        if q and q.isdigit():
            uid=int(q);count=int(con.execute("SELECT COUNT(*) FROM user_history WHERE user_id=?",(uid,)).fetchone()[0])
            rows=[(uid,count)] if count else []
        else:rows=con.execute("SELECT user_id,COUNT(*) FROM user_history GROUP BY user_id ORDER BY user_id LIMIT ?",(limit,)).fetchall()
    return {"total_observed_customers":USER_COUNT,"items":[{"user_id":int(u),"observed_products":int(c)} for u,c in rows]}
@app.get("/recommendations/popular")
def popular_recommendations(limit:int=Query(20,ge=1,le=50)):
    return {"strategy":"popularity","items":[{**(get_product(pid) or {}),"score":count,"reason":"High purchase frequency in observed prior transactions"} for pid,count in POPULAR[:limit]]}
@app.get("/recommendations/{user_id}")
def user_recommendations(user_id:int,strategy:Literal["popularity","collaborative_filtering","association_rules","content_based","hybrid"]="hybrid",limit:int=Query(10,ge=1,le=50)):
    recs,note=recommend_user(user_id,strategy,limit)
    with db() as con:has_history=con.execute("SELECT 1 FROM user_history WHERE user_id=? LIMIT 1",(user_id,)).fetchone() is not None
    return {"user_id":user_id,"strategy":strategy,"note":note,"has_observed_history":has_history,"items":payload(recs)}
@app.post("/recommendations/basket")
def basket_recommendations(request:BasketRequest):
    recs,note=recommend_basket(request.product_ids,request.strategy,request.limit)
    basket=[get_product(pid) for pid in request.product_ids]
    return {"strategy":request.strategy,"basket":basket,"note":note,"items":payload(recs)}
@app.post("/recommendations/custom")
def custom_recommendations(request:CustomRequest):
    has_history=False
    if request.user_id is not None:
        with db() as con:has_history=con.execute("SELECT 1 FROM user_history WHERE user_id=? LIMIT 1",(request.user_id,)).fetchone() is not None
    if request.user_id is not None and has_history and not request.product_ids:
        recs,note=recommend_user(request.user_id,request.strategy,request.limit)
    elif request.strategy=="popularity":
        recs=popularity_fallback(set(request.product_ids),request.limit);note="Ranked by observed purchase frequency."
    else:recs,note=recommend_basket(request.product_ids,request.strategy,request.limit)
    return {"strategy":request.strategy,"note":note,"items":payload(recs)}
@app.get("/explain/{user_id}/{product_id}")
def explain(user_id:int,product_id:int):
    with db() as con:
        item=get_product(product_id,con)
        if not item:raise HTTPException(status_code=404,detail="Product not found")
        history={p for p,_,_ in user_history(con,user_id)};explanations=[]
        for seed in list(history)[:300]:
            if con.execute("SELECT 1 FROM cf_neighbors WHERE source_product=? AND target_product=?",(seed,product_id)).fetchone():
                seed_product=get_product(seed,con)
                explanations.append({"signal":"collaborative_filtering","because":"Similar customers also purchased this product","related_product":seed_product["product_name"]})
            if con.execute("SELECT 1 FROM association_rules WHERE source_product=? AND target_product=?",(seed,product_id)).fetchone():
                seed_product=get_product(seed,con)
                explanations.append({"signal":"association_rules","because":"These products were observed together in baskets","related_product":seed_product["product_name"]})
            if len(explanations)>=6:break
    if not explanations and POPULAR_RANK.get(product_id,999)>=100:
        explanations=[{"signal":"historical","because":"Recommendation generated from stored item relationships","related_product":None}]
    return {"user_id":user_id,"product":item,"explanations":explanations,
            "note":"Explanations reflect observed associations, not causal claims."}
@app.post("/feedback")
def feedback(request:FeedbackRequest):
    if get_product(request.product_id) is None:raise HTTPException(status_code=404,detail="Product not found")
    FEEDBACK_DB.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(FEEDBACK_DB) as con:
        cur=con.execute("INSERT INTO feedback(user_id,product_id,action) VALUES(?,?,?)",(request.user_id,request.product_id,request.action))
        con.commit()
    return {"saved":True,"feedback_id":cur.lastrowid,"action":request.action}
@app.get("/feedback/summary")
def feedback_summary():
    if not FEEDBACK_DB.exists():return {"counts":{}}
    with sqlite3.connect(FEEDBACK_DB) as con:rows=con.execute("SELECT action,COUNT(*) FROM feedback GROUP BY action").fetchall()
    return {"counts":{a:int(c) for a,c in rows}}
@app.get("/analytics/departments")
def department_analytics():
    return {"items":[{"department":n,"purchase_lines":c} for n,c in sorted(DEPARTMENTS.items(),key=lambda x:-x[1])]}
