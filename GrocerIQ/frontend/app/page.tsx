'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  Activity, ArrowUpRight, BarChart3, Check, ChevronDown, CircleHelp, Clock,
  Database, FlaskConical, Home, Leaf, Loader2, Package, Plus, Search,
  ShoppingBag, ShoppingCart, Sparkles, Store, ThumbsDown, ThumbsUp, Users, X,
} from 'lucide-react';

type Product = {
  product_id: number; product_name: string; aisle: string; department: string;
  purchase_count?: number; score?: number; reason?: string;
};
type Metric = {
  model: string; 'precision@10': number; 'recall@10': number; 'hit_rate@10': number;
  'ndcg@10': number; catalog_coverage: number; avg_department_diversity: number;
  evaluated_users: number; selected?: boolean; evaluation_seconds?: number; avg_inference_ms_per_user?: number;
};
type Overview = {
  customers_in_observed_prior: number; products: number; prior_purchase_lines: number;
  prior_orders_observed: number; orders_listed_prior: number; prior_order_coverage_pct: number;
  train_users_total: number; train_users_with_observed_history: number; evaluation_users: number;
  selected_model: string; primary_metric: string; training_seconds?: number; top_products: Product[];
  department_purchase_counts: Record<string, number>; evaluation_limitations: string;
};
type Section = 'overview' | 'personalized' | 'basket' | 'catalog' | 'models';

const API = 'https://groceriq-api-deval16-hr4b.onrender.com';

const PRODUCT_IMAGES = {
  eggs: "https://images.unsplash.com/photo-1660224286794-fc173fa9295c?auto=format&fit=crop&w=900&q=80",
  milk: "https://images.unsplash.com/photo-1639151082235-406d8eb262b9?auto=format&fit=crop&w=900&q=80",
  juice: "https://images.unsplash.com/photo-1600271886742-f049cd451bba?auto=format&fit=crop&w=900&q=80",
  bread: "https://images.unsplash.com/photo-1691862331504-827800118165?auto=format&fit=crop&w=900&q=80",
  banana: "https://images.pexels.com/photos/4399936/pexels-photo-4399936.jpeg?cs=srgb&dl=pexels-enginakyurt-4399936.jpg&fm=jpg",
  apple: "https://images.unsplash.com/photo-1567306226416-28f0efdc88ce?auto=format&fit=crop&w=900&q=80",
  strawberries: "https://afamilycdn.com/150157425591193600/2023/4/30/3-16828388837911566136405.jpg",
  chicken: "https://images.unsplash.com/photo-1682991136736-a2b44623eeba?auto=format&fit=crop&w=900&q=80",
  coffee: "https://images.unsplash.com/photo-1633275513781-a04cf6d1454d?auto=format&fit=crop&w=900&q=80",
  kale: "https://www.instacart.com/image-server/548x548/filters%3Afill%28FFFFFF%2Ctrue%29%3Aformat%28jpg%29/d2lnr5mha7bycj.cloudfront.net/product-image/file/large_f5866898-4202-432b-bf3c-9148baed62b9.jpg",
  asparagus: "https://storage.googleapis.com/images-prs-prd-c7e7986.prs.prd.v8.commerce.mi9cloud.com/product-images/zoom/00000000040808_1",
  tomatoes: "https://samrudhseeds.com/lovable-uploads/hybrid-tomato-seeds-india-samrudh.webp",
  onions: "https://static.wixstatic.com/media/d01f35_3881e1cc981343b8824985d0e29db756~mv2.png/v1/fill/w_1254%2Ch_1254%2Cal_c%2Cq_90%2Cenc_avif%2Cquality_auto/d01f35_3881e1cc981343b8824985d0e29db756~mv2.png",
  mushrooms: "https://palmyraorders.com/cdn/shop/files/mushroom-button-white-pkt-250g.jpg?v=1755773218&width=1214",
  spinach: "https://snapcalorie-webflow-website.s3.us-east-2.amazonaws.com/media/food_pics_v2/medium/baby_spinat.jpg",
  lettuce: "https://st.bigc-cs.com/cdn-cgi/image/format%3Dwebp%2Cquality%3D90/public/media/catalog/product/05/02/0213405/0213405_1-20260403150927-.jpg",
  peppers: "https://images.unsplash.com/photo-1739860818911-7234c0b5f12a?auto=format&fit=crop&fm=jpg&ixlib=rb-4.1.0&q=60&w=1200",
  carrots: "https://static1.chronodrive.com/img/PM/Z/0/59/0Z_122659.jpg",
  potatoes: "https://d2lnr5mha7bycj.cloudfront.net/product-image/file/large_d7616479-64a9-4e67-b37a-0cc8c316613f.png",
  cucumbers: "https://gb.static.quickcommerce.org/products/7784b3f3-de9c-45a4-8917-633a3c623735.png",
  zucchini: "https://prod-waitrose.azureedge.net/media/images/04.03_Waitrose_July_Corg105_RT.2e16d0ba.fill-1500x1500.jpg",
  oranges: "https://s.alicdn.com/@sc04/kf/A2185d5923d45428f8c15182959a6f56bA.jpg_640x640.jpg",
  grapes: "https://rumisupermarket.com.au/cdn/shop/files/Grapes-Red-500g.jpg?v=1724731118&width=488"
} as const;

function getProductImage(product: Product): string | undefined {
  const name = product.product_name.toLowerCase();
  const category = (product.aisle + " " + product.department).toLowerCase();

  // Match the actual product name first. Never use a generic "produce" photo
  // for unrelated vegetables such as kale, asparagus, tomatoes and onions.
  if (/orange juice|\bjuice\b|lemonade|smoothie/.test(name)) return PRODUCT_IMAGES.juice;
  if (/\beggs?\b/.test(name) || /\beggs?\b/.test(category)) return PRODUCT_IMAGES.eggs;
  if (/\bkale\b|collard greens?/.test(name)) return PRODUCT_IMAGES.kale;
  if (/\basparagus\b/.test(name)) return PRODUCT_IMAGES.asparagus;
  if (/\btomatoes?\b/.test(name)) return PRODUCT_IMAGES.tomatoes;
  if (/\b(red onions?|onions?|shallots?)\b/.test(name)) return PRODUCT_IMAGES.onions;
  if (/\b(mushrooms?|cremini|portobello)\b/.test(name)) return PRODUCT_IMAGES.mushrooms;
  if (/\bstrawberries?\b/.test(name)) return PRODUCT_IMAGES.strawberries;
  if (/\bspinach\b/.test(name)) return PRODUCT_IMAGES.spinach;
  if (/\b(lettuce|romaine|iceberg)\b/.test(name)) return PRODUCT_IMAGES.lettuce;
  if (/\b(bell peppers?|capsicum|peppers?)\b/.test(name)) return PRODUCT_IMAGES.peppers;
  if (/\bcarrots?\b/.test(name)) return PRODUCT_IMAGES.carrots;
  if (/\b(sweet potatoes?|potatoes?|yams?)\b/.test(name)) return PRODUCT_IMAGES.potatoes;
  if (/\bcucumbers?\b/.test(name)) return PRODUCT_IMAGES.cucumbers;
  if (/\b(zucchini|courgette)\b/.test(name)) return PRODUCT_IMAGES.zucchini;
  if (/\b(oranges?|mandarins?|tangerines?)\b/.test(name)) return PRODUCT_IMAGES.oranges;
  if (/\bgrapes?\b/.test(name)) return PRODUCT_IMAGES.grapes;
  if (/\bmilk\b|yogurt|curd|buttermilk|cream|butter/.test(name)) return PRODUCT_IMAGES.milk;
  if (/\bcoffee\b|espresso|latte|coffee beans/.test(name)) return PRODUCT_IMAGES.coffee;
  if (/\b(chicken|poultry|turkey|meat|beef|pork)\b/.test(name)) return PRODUCT_IMAGES.chicken;
  if (/\b(bread|bagel|baguette|bun|toast|rolls?)\b/.test(name)) return PRODUCT_IMAGES.bread;
  if (/\b(bananas?|plantains?)\b/.test(name)) return PRODUCT_IMAGES.banana;
  if (/\b(apple|apples|pear|pears)\b/.test(name)) return PRODUCT_IMAGES.apple;

  // Keep broad aisle fallbacks only for categories where the visual is still
  // representative. Unknown produce intentionally uses the initials fallback.
  if (/\bdairy\b/.test(category)) return PRODUCT_IMAGES.milk;
  if (/\bbakery\b/.test(category)) return PRODUCT_IMAGES.bread;
  if (/\b(meat|poultry)\b/.test(category)) return PRODUCT_IMAGES.chicken;
  if (/\b(beverages|juice)\b/.test(category)) return PRODUCT_IMAGES.juice;
  return undefined;
}
const moneyless = (n?: number) => n == null ? '—' : n.toLocaleString('en-IN');
const label = (s: string) => s.replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase());

function ProductCard({ product, onAdd, onFeedback, compact = false }: {
  product: Product; onAdd: (p: Product) => void; onFeedback: (p: Product, action: 'like'|'dislike') => void; compact?: boolean;
}) {
  const letters = product.product_name.split(' ').slice(0, 2).map(x => x[0]).join('').toUpperCase();
  const tint = ['mint', 'peach', 'lavender', 'sand'][Math.abs(product.product_id) % 4];
  const image = getProductImage(product);
  return <article className={`product-card ${compact ? 'compact' : ''}`}>
    <div className={"product-art " + tint}>
      <span className="product-art-fallback">{letters}</span>
      {image && <img src={image} alt={"Illustrative " + (product.department || "grocery") + " photo for " + product.product_name} loading="lazy" onError={event => { event.currentTarget.style.display = "none"; }} /> }
      <small>{product.department}</small>
    </div>
    <div className="product-info">
      <div className="product-overline">{product.aisle}</div>
      <h3>{product.product_name}</h3>
      <div className="product-meta"><span>{product.department}</span>{product.purchase_count != null && <span>{moneyless(product.purchase_count)} purchase lines</span>}</div>
      {product.reason && <p className="reason"><Sparkles size={12}/>{product.reason}</p>}
      <div className="product-actions">
        <button className="add-button" onClick={() => onAdd(product)}><Plus size={15}/> Add to basket</button>
        <button className="icon-button" title="Like recommendation" onClick={() => onFeedback(product, 'like')}><ThumbsUp size={15}/></button>
        <button className="icon-button" title="Dislike recommendation" onClick={() => onFeedback(product, 'dislike')}><ThumbsDown size={15}/></button>
      </div>
    </div>
  </article>;
}

function MetricCard({ labelText, value, note, icon: Icon }: { labelText: string; value: string; note: string; icon: any }) {
  return <div className="metric-card"><div className="metric-top"><span>{labelText}</span><span className="metric-icon"><Icon size={17}/></span></div><strong>{value}</strong><small>{note}</small></div>;
}

export default function HomePage() {
  const [section, setSection] = useState<Section>('overview');
  const [overview, setOverview] = useState<Overview | null>(null);
  const [models, setModels] = useState<Metric[]>([]);
  const [pipelineTrainingSeconds, setPipelineTrainingSeconds] = useState<number | null>(null);
  const [popular, setPopular] = useState<Product[]>([]);
  const [recommendations, setRecommendations] = useState<Product[]>([]);
  const [results, setResults] = useState<Product[]>([]);
  const [users, setUsers] = useState<{user_id:number; observed_products:number}[]>([]);
  const [userId, setUserId] = useState('');
  const [strategy, setStrategy] = useState('collaborative_filtering');
  const [query, setQuery] = useState('');
  const [globalSearch, setGlobalSearch] = useState('');
  const [basket, setBasket] = useState<Product[]>([]);
  const [basketRecs, setBasketRecs] = useState<Product[]>([]);
  const [basketReady, setBasketReady] = useState(false);
  const [basketLoading, setBasketLoading] = useState(false);
  const [basketError, setBasketError] = useState('');
  const [basketNote, setBasketNote] = useState('');
  const [basketRetry, setBasketRetry] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');

  const get = useCallback(async (path: string) => {
    const r = await fetch(`${API}${path}`, { cache: 'no-store' });
    if (!r.ok) throw new Error(`${path}: API error ${r.status}`);
    return r.json();
  }, []);

  useEffect(() => {
    let live = true;
    Promise.all([get('/analytics/overview'), get('/models'), get('/recommendations/popular?limit=12'), get('/users?limit=100')])
      .then(([o, m, p, u]) => {
        if (!live) return;
        setOverview(o); setModels(m.results || []); setPipelineTrainingSeconds(m.training_seconds ?? null); setPopular(p.items || []); setUsers(u.items || []);
        const first = u.items?.[0]?.user_id;
        if (first) setUserId(String(first));
      }).catch((err: unknown) => {
        if (!live) return;
        console.error('GrocerIQ API bootstrap failed:', err);
        setError(err instanceof Error ? `API request failed: ${err.message}` : 'API request failed for an unknown reason.');
      });
    return () => { live = false; };
  }, [get]);

  // Keep the guest basket between visits on this browser.
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem('groceriq-basket-v1');
      if (saved) {
        const parsed: unknown = JSON.parse(saved);
        if (Array.isArray(parsed)) {
          setBasket(parsed.filter((item): item is Product =>
            Boolean(item && typeof item === 'object' &&
              Number.isInteger((item as Product).product_id) &&
              typeof (item as Product).product_name === 'string')
          ));
        }
      }
    } catch {
      window.localStorage.removeItem('groceriq-basket-v1');
    }
    setBasketReady(true);
  }, []);

  useEffect(() => {
    if (basketReady) window.localStorage.setItem('groceriq-basket-v1', JSON.stringify(basket));
  }, [basket, basketReady]);

  // Recommendations refresh automatically whenever the basket changes.
  useEffect(() => {
    let live = true;
    if (!basketReady) return;
    if (basket.length === 0) {
      setBasketRecs([]);
      setBasketNote('');
      setBasketError('');
      setBasketLoading(false);
      return;
    }
    setBasketLoading(true);
    setBasketError('');
    fetch(`${API}/recommendations/basket`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      cache: 'no-store',
      body: JSON.stringify({
        product_ids: basket.map(product => product.product_id),
        strategy: 'association_rules',
        limit: 8
      })
    }).then(async response => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || `Recommendation API returned ${response.status}`);
      return data;
    }).then(data => {
      if (!live) return;
      setBasketRecs(data.items || []);
      setBasketNote(data.note || 'Suggestions are based on historical grocery baskets.');
    }).catch((err: unknown) => {
      if (!live) return;
      console.error('Basket recommendation request failed:', err);
      setBasketError(err instanceof Error ? err.message : 'Suggestions could not be generated.');
      setBasketRecs([]);
    }).finally(() => {
      if (live) setBasketLoading(false);
    });
    return () => { live = false; };
  }, [basket, basketReady, basketRetry]);

  const loadRecommendations = useCallback(async (uid = userId, model = strategy) => {
    if (!uid) return;
    setBusy(true); setError('');
    try { const d = await get(`/recommendations/${uid}?strategy=${model}&limit=12`); setRecommendations(d.items || []); }
    catch { setError('Could not load personalized recommendations. Check the customer ID and API status.'); }
    finally { setBusy(false); }
  }, [get, strategy, userId]);

  useEffect(() => { if (userId) loadRecommendations(userId, strategy); }, [userId, strategy, loadRecommendations]);

  const searchProducts = useCallback(async (q: string) => {
    setBusy(true);
    try { const d = await get(`/products?q=${encodeURIComponent(q)}&limit=40`); setResults(d.items || []); }
    catch { setError('Product search failed. Check that the API is reachable.'); }
    finally { setBusy(false); }
  }, [get]);

  useEffect(() => { if (section === 'catalog') searchProducts(query); }, [section, query, searchProducts]);

  const showToast = (message: string) => { setToast(message); window.setTimeout(() => setToast(''), 2400); };
  const addToBasket = (product: Product) => {
    if (basket.some(item => item.product_id === product.product_id)) {
      showToast(`${product.product_name} is already in your basket`);
      return;
    }
    setBasket(current => current.some(item => item.product_id === product.product_id) ? current : [...current, product]);
    showToast(`${product.product_name} added to basket`);
  };
  const removeFromBasket = (id: number) => {
    const removed = basket.find(product => product.product_id === id);
    setBasket(current => current.filter(product => product.product_id !== id));
    if (removed) showToast(`${removed.product_name} removed from basket`);
  };
  const addAllBasketRecommendations = () => {
    const existing = new Set(basket.map(product => product.product_id));
    const additions = basketRecs.filter(product => !existing.has(product.product_id));
    if (!additions.length) {
      showToast('All suggestions are already in your basket');
      return;
    }
    setBasket(current => {
      const ids = new Set(current.map(product => product.product_id));
      return [...current, ...additions.filter(product => !ids.has(product.product_id))];
    });
    showToast(`Added ${additions.length} suggestions to your basket`);
  };
  const sendFeedback = async (product: Product, action: 'like'|'dislike') => {
    try {
      await fetch(`${API}/feedback`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ user_id: userId ? Number(userId) : null, product_id: product.product_id, action }) });
      showToast('Feedback saved');
    } catch { showToast('Feedback could not be saved'); }
  };


  const activeTitle = ({overview:'Overview', personalized:'For you', basket:'Smart basket', catalog:'Product catalogue', models:'Model evaluation'} as Record<Section,string>)[section];
  const selectedMetric = models.find(m => m.model === overview?.selected_model);
  const maxDept = Math.max(1, ...Object.values(overview?.department_purchase_counts || {}));

  return <main className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Leaf size={21}/></div><div><b>grocer<span>IQ</span></b><small>GROCERY INTELLIGENCE</small></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav>
        <button className={section==='overview'?'active':''} onClick={()=>setSection('overview')}><Home size={17}/>Overview</button>
        <button className={section==='personalized'?'active':''} onClick={()=>setSection('personalized')}><Sparkles size={17}/>For you</button>
        <button className={section==='basket'?'active':''} onClick={()=>setSection('basket')}><ShoppingCart size={17}/>Smart basket <em>{basket.length}</em></button>
        <button className={section==='catalog'?'active':''} onClick={()=>setSection('catalog')}><Store size={17}/>Product catalogue</button>
      </nav>
      <div className="workspace-label second">INTELLIGENCE</div>
      <nav><button className={section==='models'?'active':''} onClick={()=>setSection('models')}><FlaskConical size={17}/>Model evaluation</button></nav>
      <div className="sidebar-bottom">
        <div className="data-status"><span className="pulse-dot"/><div><b>{error ? "API connection issue" : "Model services online"}</b><small>{error ? "Check backend URL" : "Backend API connection"}</small></div></div>
        <div className="profile"><div className="avatar">GI</div><div><b>GrocerIQ workspace</b><small>Research environment</small></div><ChevronDown size={15}/></div>
      </div>
    </aside>

    <section className="main-panel">
      <header className="topbar">
        <div className="breadcrumb">Workspace <span>/</span> <b>{activeTitle}</b></div>
        <form className="global-search" role="search" onSubmit={e=>{e.preventDefault();setQuery(globalSearch.trim());setSection('catalog');}}>
          <Search size={17}/>
          <input value={globalSearch} onChange={e=>setGlobalSearch(e.target.value)} placeholder="Search groceries (e.g. bread, milk, eggs)" aria-label="Search all groceries"/>
          {globalSearch && <button className="global-search-clear" type="button" onClick={()=>setGlobalSearch('')} aria-label="Clear search"><X size={14}/></button>}
          <button className="global-search-submit" type="submit">Search</button>
        </form>
        <div className="topbar-right"><span className="date-label"><Activity size={14}/> ML recommendation engine</span><div className="user-avatar">G</div></div>
      </header>
      <div className="content-wrap">
        <div className="page-heading"><div><div className="eyebrow">GROCERY RECOMMENDATION PLATFORM</div><h1>{activeTitle}<span>.</span></h1><p>Purchase intelligence built from historical grocery baskets.</p></div>
          {section === 'personalized' && <div className="selector-wrap"><label>Customer profile</label><select value={userId} onChange={e=>setUserId(e.target.value)}><option value="">Select customer</option>{users.map(u=><option key={u.user_id} value={u.user_id}>Customer #{u.user_id} · {u.observed_products} products</option>)}</select></div>}
        </div>

        {error && <div className="alert"><CircleHelp size={17}/>{error}<button onClick={()=>setError('')}><X size={15}/></button></div>}
        {section === 'overview' && <>
          <div className="hero-panel"><div className="hero-copy"><div className="hero-chip"><span className="pulse-dot"/> LIVE RECOMMENDATION WORKSPACE</div><h2>Make every basket<br/><i>more intelligent.</i></h2><p>Explore customer behaviour, discover product relationships and evaluate recommendation strategies trained on real grocery transactions.</p><button className="hero-button" onClick={()=>setSection('personalized')}>Explore recommendations <span>↗</span></button></div><div className="hero-art"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit-center"><ShoppingBag size={42}/></div><div className="orbit-bubble bubble-a">🥑</div><div className="orbit-bubble bubble-b">🥦</div><div className="orbit-bubble bubble-c">🍓</div><div className="orbit-bubble bubble-d">🥛</div><div className="orbit-tag"><Sparkles size={13}/> PERSONALIZED</div></div></div>
          <div className="section-row"><div><h2>Dataset overview</h2><p>Coverage of the uploaded Instacart transaction subset</p></div><span className="source-pill"><Database size={13}/> Instacart · CSV data</span></div>
          <div className="metrics-grid">
            <MetricCard labelText="Observed customers" value={moneyless(overview?.customers_in_observed_prior)} note="With at least one prior purchase" icon={Users}/>
            <MetricCard labelText="Product catalogue" value={moneyless(overview?.products)} note="Unique grocery products" icon={Package}/>
            <MetricCard labelText="Prior purchase lines" value={moneyless(overview?.prior_purchase_lines)} note="Observed historical item records" icon={ShoppingBag}/>
            <MetricCard labelText="Evaluation customers" value={moneyless(overview?.evaluation_users)} note="Held-out next-basket sample" icon={FlaskConical}/>
          </div>
          <div className="two-col-grid">
            <div className="panel-card"><div className="card-heading"><div><h3>Selected recommendation model</h3><p>Highest observed NDCG@10 in this evaluation</p></div><span className="model-tag"><Check size={13}/> SELECTED</span></div>
              <div className="model-highlight"><div className="model-symbol"><Sparkles size={22}/></div><div><small>BEST PERFORMING MODEL</small><h2>{label(overview?.selected_model || '—')}</h2><span>Item-item collaborative filtering</span></div></div>
              <div className="model-stats"><div><small>NDCG@10</small><b>{selectedMetric ? selectedMetric['ndcg@10'].toFixed(5) : '—'}</b></div><div><small>Recall@10</small><b>{selectedMetric ? selectedMetric['recall@10'].toFixed(5) : '—'}</b></div><div><small>Hit rate@10</small><b>{selectedMetric ? selectedMetric['hit_rate@10'].toFixed(3) : '—'}</b></div></div><div className="pipeline-time"><Clock size={13}/> End-to-end training pipeline: {pipelineTrainingSeconds == null ? '—' : `${pipelineTrainingSeconds.toFixed(1)}s`}</div>
              <button className="text-link" onClick={()=>setSection('models')}>View full model comparison <span>→</span></button>
            </div>
            <div className="panel-card"><div className="card-heading"><div><h3>Purchase mix by department</h3><p>Observed prior purchase lines</p></div><BarChart3 size={18} className="muted-icon"/></div>
              <div className="department-bars">{Object.entries(overview?.department_purchase_counts || {}).sort((a,b)=>b[1]-a[1]).slice(0,7).map(([name,value])=><div className="bar-row" key={name}><div><span>{name}</span><b>{moneyless(value)}</b></div><div className="bar-track"><div style={{width:`${value/maxDept*100}%`}}/></div></div>)}</div>
            </div>
          </div>
          <div className="section-row spaced"><div><h2>Popular in the observed data</h2><p>Frequently purchased products — not live sales or inventory</p></div><button className="subtle-button" onClick={()=>setSection('catalog')}>Browse catalogue <span>→</span></button></div>
          <div className="product-grid">{popular.slice(0,4).map(p=><ProductCard key={p.product_id} product={p} onAdd={addToBasket} onFeedback={sendFeedback} compact/>)}</div>
          {overview && <div className="coverage-note"><div className="note-icon"><CircleHelp size={18}/></div><div><b>Dataset coverage note</b><p>The uploaded prior CSV covers {overview.prior_order_coverage_pct}% of prior orders listed in orders.csv. Personalized results and evaluation are therefore conditional on observed history, not complete customer purchase histories.</p></div></div>}
        </>}

        {section === 'personalized' && <>
          <div className="recommend-controls"><div><h2>Recommendations based on purchase behaviour</h2><p>Choose a real customer ID represented in the uploaded prior transactions.</p></div><select value={strategy} onChange={e=>setStrategy(e.target.value)}><option value="collaborative_filtering">Collaborative filtering</option><option value="hybrid">Hybrid ranking</option><option value="association_rules">Association rules</option><option value="content_based">Content-based</option><option value="popularity">Popularity baseline</option></select></div>
          <div className="info-strip"><Sparkles size={17}/><div><b>Personalized for customer {userId || '—'}</b><span>Products already present in the observed history are excluded from recommendations.</span></div><button onClick={()=>loadRecommendations()}>Refresh <ArrowUpRight size={14}/></button></div>
          {busy ? <div className="loading-state"><Loader2 className="spin"/>Loading recommendations…</div> : <div className="product-grid">{recommendations.map(p=><ProductCard key={p.product_id} product={p} onAdd={addToBasket} onFeedback={sendFeedback}/>)}</div>}
        </>}

        {section === 'basket' && <>
          <div className="complete-basket-hero">
            <div>
              <span className="complete-basket-kicker"><Sparkles size={13}/> SMART BASKET ASSISTANT</span>
              <h2>Complete your basket<span>.</span></h2>
              <p>Add groceries and GrocerIQ will find products that shoppers often bought alongside them.</p>
            </div>
            <div className="complete-basket-count">
              <ShoppingBag size={19}/>
              <strong>{basket.length}</strong>
              <small>products selected</small>
            </div>
          </div>

          <div className="basket-layout complete-basket-layout">
            <div className="panel-card basket-card complete-basket-card">
              <div className="card-heading">
                <div><h3>Your basket</h3><p>{basket.length ? 'Your selected groceries. Suggestions update when this changes.' : 'Start with a product you need today.'}</p></div>
                <span className="basket-count">{basket.length} PRODUCTS</span>
              </div>
              {basket.length === 0 ? <div className="empty-state complete-basket-empty">
                <div className="empty-icon"><ShoppingCart size={26}/></div>
                <h3>Your basket is ready to fill</h3>
                <p>Search the catalogue or start with a popular grocery. Your basket is saved in this browser.</p>
                <button className="primary-button" onClick={()=>setSection('catalog')}><Search size={14}/> Find groceries</button>
              </div> : <>
                <div className="basket-items complete-basket-items">
                  {basket.map(product => {
                    const image = getProductImage(product);
                    const initials = product.product_name.split(' ').slice(0,2).map(word=>word[0]).join('').toUpperCase();
                    const tint = ['mint','peach','lavender','sand'][Math.abs(product.product_id)%4];
                    return <div className="basket-item complete-basket-item" key={product.product_id}>
                      <div className={"basket-item-photo " + tint}>
                        <span>{initials}</span>
                        {image && <img src={image} alt={product.product_name} loading="lazy" onError={event=>{event.currentTarget.style.display='none';}}/>}
                      </div>
                      <div className="basket-product">
                        <b>{product.product_name}</b>
                        <small>{product.aisle} · {product.department}</small>
                        <span>Added to your shopping basket</span>
                      </div>
                      <button className="remove-basket-button" onClick={()=>removeFromBasket(product.product_id)} aria-label={"Remove "+product.product_name}><X size={16}/></button>
                    </div>;
                  })}
                </div>
                <div className="basket-card-footer">
                  <button className="subtle-button" onClick={()=>setSection('catalog')}><Plus size={13}/> Add more groceries</button>
                  <button className="text-link" onClick={()=>{setBasket([]);showToast('Basket cleared');}}>Clear basket</button>
                </div>
              </>}
            </div>

            <aside className="panel-card basket-summary complete-basket-summary">
              <div className="complete-summary-heading"><span className="complete-summary-icon"><Sparkles size={17}/></span><div><h3>Basket intelligence</h3><p>Live from your selected products</p></div></div>
              <div className="complete-summary-total"><strong>{basket.length}</strong><span>unique products in your basket</span></div>
              <div className="summary-line"><span>Departments covered</span><b>{new Set(basket.map(product=>product.department)).size}</b></div>
              <div className="summary-line"><span>Complementary ideas</span><b>{basketLoading ? 'Finding…' : basketRecs.length}</b></div>
              <div className="summary-line"><span>Recommendation model</span><b>Co-purchase rules</b></div>
              <div className="basket-signal-box">
                <div><Check size={14}/><span>Observed co-purchase patterns</span></div>
                <div><Check size={14}/><span>Cross-aisle complements only</span></div>
                <div><Check size={14}/><span>Same-aisle alternatives filtered</span></div>
              </div>
              <div className="basket-disclaimer">Suggestions use observed historical co-purchase patterns. Prices, stock and checkout are not part of this dataset.</div>
            </aside>
          </div>

          <div className="complete-recommendations-heading">
            <div>
              <span className="complete-basket-kicker"><Sparkles size={13}/> PERSONALIZED BASKET IDEAS</span>
              <h2>{basket.length ? 'Complete your basket' : 'Popular groceries to get started'}</h2>
              <p>{basket.length ? 'Frequently bought alongside the products you selected.' : 'Add a product first to unlock recommendations tailored to your basket.'}</p>
            </div>
            <div className="complete-recommendation-actions">
              {basket.length > 0 && <button className="subtle-button" onClick={()=>setBasketRetry(value=>value+1)} disabled={basketLoading}><Activity size={13}/> Refresh</button>}
              {basket.length > 0 && basketRecs.length > 0 && <button className="primary-button" onClick={addAllBasketRecommendations}><Plus size={14}/> Add all {basketRecs.length}</button>}
            </div>
          </div>

          {basketNote && basket.length > 0 && <div className="basket-data-note"><Sparkles size={14}/><span>{basketNote}</span></div>}

          {basket.length === 0 ? <div className="product-grid complete-basket-starters">
              {popular.slice(0,4).map(product=><ProductCard key={product.product_id} product={product} onAdd={addToBasket} onFeedback={sendFeedback}/>)}
            </div> : basketLoading ? <div className="basket-recommendation-loading"><Loader2 className="spin" size={19}/><div><b>Finding groceries that go together…</b><span>Comparing your basket with historical shopping patterns.</span></div></div>
            : basketError ? <div className="basket-recommendation-error"><div><b>We couldn't complete your basket suggestions.</b><span>{basketError}</span></div><button className="subtle-button" onClick={()=>setBasketRetry(value=>value+1)}>Try again</button></div>
            : basketRecs.length > 0 ? <div className="product-grid">{basketRecs.map(product=><ProductCard key={product.product_id} product={product} onAdd={addToBasket} onFeedback={sendFeedback}/>)}</div>
            : <div className="basket-recommendation-empty"><Check size={18}/><div><b>Your basket looks covered.</b><span>We couldn't find additional strong product matches. Try adding another item to explore more combinations.</span></div></div>}
        </>}

        {section === 'catalog' && <>
          <div className="catalog-toolbar"><div className="search-box"><Search size={18}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search groceries by name, aisle or department…"/><kbd>⌕</kbd></div><span>{results.length} results shown</span></div>
          {busy ? <div className="loading-state"><Loader2 className="spin"/>Searching catalogue…</div> : <div className="product-grid">{results.map(p=><ProductCard key={p.product_id} product={p} onAdd={addToBasket} onFeedback={sendFeedback}/>)}</div>}
        </>}

        {section === 'models' && <>
          <div className="evaluation-banner"><div className="evaluation-icon"><FlaskConical size={25}/></div><div><span>OFFLINE NEXT-BASKET EVALUATION</span><h2>Five recommendation strategies. One honest comparison.</h2><p>All models use the same eligible customer sample and the same held-out target baskets.</p></div></div>
          <div className="section-row"><div><h2>Model performance</h2><p>Metrics from {moneyless(overview?.evaluation_users)} eligible customers · K = 10</p></div><span className="source-pill">Primary metric: NDCG@10</span></div>
          <div className="table-wrap"><table><thead><tr><th>MODEL</th><th>PRECISION@10</th><th>RECALL@10</th><th>HIT RATE@10</th><th>NDCG@10</th><th>CATALOG COVERAGE</th><th>DEPT. DIVERSITY</th><th>EVALUATION S</th><th>INFERENCE MS / USER</th><th>STATUS</th></tr></thead><tbody>{models.map(m=><tr key={m.model} className={m.selected?'chosen-row':''}><td><b>{label(m.model)}</b>{m.model==='collaborative_filtering' && <small>Item-item co-customer similarity</small>}</td><td>{m['precision@10'].toFixed(4)}</td><td>{m['recall@10'].toFixed(4)}</td><td>{m['hit_rate@10'].toFixed(4)}</td><td className="strong-cell">{m['ndcg@10'].toFixed(5)}</td><td>{(m.catalog_coverage*100).toFixed(2)}%</td><td>{(m.avg_department_diversity*100).toFixed(1)}%</td><td>{(m.evaluation_seconds ?? 0).toFixed(3)}</td><td>{(m.avg_inference_ms_per_user ?? 0).toFixed(3)}</td><td>{m.selected?<span className="selected-pill"><Check size={12}/> Selected</span>:<span className="muted-status">Evaluated</span>}</td></tr>)}</tbody></table></div>
          <div className="two-col-grid model-bottom"><div className="panel-card"><h3>NDCG@10 comparison</h3><p>Higher values indicate better-ranked relevant products.</p><div className="rank-bars">{models.map(m=><div className="rank-row" key={m.model}><div><span>{label(m.model)}</span><b>{m['ndcg@10'].toFixed(5)}</b></div><div className="rank-track"><div className={m.selected?'winner-bar':''} style={{width:`${m['ndcg@10'] / Math.max(...models.map(x=>x['ndcg@10']),0.00001)*100}%`}}/></div></div>)}</div></div>
            <div className="panel-card"><h3>Evaluation methodology</h3><p>How the offline comparison was run</p><div className="method-list"><div><Check size={15}/><span>Model fit uses observed prior transactions only.</span></div><div><Check size={15}/><span>The supplied train basket is treated as the next-basket target.</span></div><div><Check size={15}/><span>Only customers with observed prior history are included.</span></div><div><Check size={15}/><span>Precision, recall, hit rate and NDCG are computed at K = 10.</span></div></div></div></div>
          <div className="coverage-note warning"><div className="note-icon"><CircleHelp size={18}/></div><div><b>Interpret results with care</b><p>{overview?.evaluation_limitations}</p></div></div>
        </>}
        <footer className="footer"><span>GrocerIQ · Machine Learning Research Project</span><span>Real transaction data · No fabricated prices or ratings</span></footer>
      </div>
    </section>
    {toast && <div className="toast"><Check size={15}/>{toast}</div>}
    <button className="floating-basket" onClick={()=>setSection('basket')}><ShoppingCart size={18}/><span>{basket.length}</span></button>
  </main>;
}
