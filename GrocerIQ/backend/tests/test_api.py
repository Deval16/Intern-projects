from fastapi.testclient import TestClient
from app.main import app, USER_HISTORY, PRODUCTS

client = TestClient(app)


def test_health():
    r = client.get('/health')
    assert r.status_code == 200
    assert r.json()['model_loaded'] is True
    assert r.json()['products_loaded'] > 1000


def test_catalog_search_returns_real_products():
    r = client.get('/products', params={'q': 'banana', 'limit': 10})
    assert r.status_code == 200
    body = r.json()
    assert body['items']
    assert all('product_name' in x for x in body['items'])


def test_known_user_recommendations():
    user_id = next(iter(USER_HISTORY))
    r = client.get(f'/recommendations/{user_id}', params={'strategy': 'collaborative_filtering', 'limit': 5})
    assert r.status_code == 200
    assert len(r.json()['items']) == 5


def test_unknown_user_gets_cold_start():
    r = client.get('/recommendations/999999999', params={'limit': 5})
    assert r.status_code == 200
    assert r.json()['has_observed_history'] is False
    assert len(r.json()['items']) == 5


def test_empty_and_valid_basket():
    empty = client.post('/recommendations/basket', json={'product_ids': [], 'limit': 5})
    assert empty.status_code == 200
    pid = next(iter(PRODUCTS))
    full = client.post('/recommendations/basket', json={'product_ids': [pid], 'limit': 5})
    assert full.status_code == 200
    assert all(x['product_id'] != pid for x in full.json()['items'])


def test_unknown_product_returns_404():
    r = client.get('/products/999999999')
    assert r.status_code == 404


def test_models_metrics_are_available():
    r = client.get('/models')
    assert r.status_code == 200
    assert r.json()['results']
    assert r.json()['selected_model'] == 'collaborative_filtering'


def test_feedback_is_persisted():
    pid = next(iter(PRODUCTS))
    r = client.post('/feedback', json={'user_id': None, 'product_id': pid, 'action': 'like'})
    assert r.status_code == 200
    assert r.json()['saved'] is True


def test_product_detail_contains_similarity_results():
    pid = next(iter(PRODUCTS))
    r = client.get(f'/products/{pid}')
    assert r.status_code == 200
    assert 'similar_products' in r.json()


def test_explanation_endpoint_returns_signal_structure():
    user_id = next(iter(USER_HISTORY))
    pid = next(iter(PRODUCTS))
    r = client.get(f'/explain/{user_id}/{pid}')
    assert r.status_code == 200
    assert 'explanations' in r.json()


def test_custom_basket_recommendation():
    pid = next(iter(PRODUCTS))
    r = client.post('/recommendations/custom', json={'product_ids': [pid], 'strategy': 'hybrid', 'limit': 5})
    assert r.status_code == 200
    assert len(r.json()['items']) == 5


def test_analytics_overview_contains_coverage_limitation():
    r = client.get('/analytics/overview')
    assert r.status_code == 200
    body = r.json()
    assert body['prior_order_coverage_pct'] < 10
    assert 'incomplete' in body['evaluation_limitations'].lower()
