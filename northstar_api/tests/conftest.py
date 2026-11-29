"""Tests run against the real PostgreSQL in Docker. Each test starts from a freshly seeded `northstar` schema."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.init_db import reset

API = '/api/v1'
PASSWORD = 'Northstar@123'
EMAILS = {
    'farah': 'farah.khan@northstar.test',      # ADMIN, no contract access
    'kavya': 'kavya.rao@northstar.test',       # PROCUREMENT: CLM-101, 102, 104
    'priya': 'priya.nair@northstar.test',      # FINANCE
    'sanjay': 'sanjay.mehta@northstar.test',   # LEGAL
    'anita': 'anita.desai@northstar.test',     # APPROVER
    'rahul': 'rahul.verma@northstar.test',     # PROCUREMENT: CLM-103, 105
}


@pytest.fixture(scope='session')
def client():
    return TestClient(app)


@pytest.fixture(scope='session')
def tokens(client):
    reset()
    out = {}
    for name, email in EMAILS.items():
        r = client.post(f'{API}/auth/login', json={'email': email, 'password': PASSWORD})
        assert r.status_code == 200, r.text
        out[name] = r.json()['access_token']
    return out


@pytest.fixture(autouse=True)
def fresh_db(tokens):
    reset()


@pytest.fixture
def api(client, tokens):
    """api('kavya', 'get', '/contracts') -> response"""
    def call(who, method, path, **kwargs):
        headers = {'Authorization': f'Bearer {tokens[who]}'} if who else {}
        return client.request(method.upper(), API + path, headers=headers, **kwargs)
    return call
