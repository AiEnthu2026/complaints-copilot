import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from agent import config
from api.auth import LOGIN, get_keys
from api.main import app, get_graph, get_loader

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "ENTRA_TENANT_ID", "t1")
    monkeypatch.setattr(config, "ENTRA_CLIENT_ID", "api1")
    keys = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=KEY.public_key()))
    monkeypatch.setattr(app, "dependency_overrides", {
        get_keys: lambda: keys, get_graph: lambda: None, get_loader: lambda: lambda cid: None})
    return TestClient(app)


def _auth(key=KEY, **changes):
    claims = {"aud": "api1", "iss": f"{LOGIN}/t1/v2.0", "exp": time.time() + 60, "roles": ["Runs.Start"], **changes}
    return {"Authorization": f"Bearer {jwt.encode(claims, key, algorithm='RS256')}"}


def test_no_token_is_401(client):
    assert client.post("/complaints/1/runs").status_code == 401


@pytest.mark.parametrize("headers", [
    _auth(key=OTHER), _auth(aud="other-api"), _auth(iss=f"{LOGIN}/t2/v2.0"), _auth(exp=time.time() - 60)],
    ids=["signature", "audience", "issuer", "expired"])
def test_bad_token_is_401(client, headers):
    assert client.post("/complaints/1/runs", headers=headers).status_code == 401


def test_starter_passes_auth_but_cannot_approve(client):
    assert client.post("/complaints/1/runs", headers=_auth()).status_code == 404
    assert client.post("/runs/r1/review", headers=_auth(), json={"action": "approve"}).status_code == 403


def test_approver_cannot_start(client):
    assert client.post("/complaints/1/runs", headers=_auth(roles=["Drafts.Approve"])).status_code == 403


def test_no_roles_is_403(client):
    assert client.post("/complaints/1/runs", headers=_auth(roles=[])).status_code == 403


def test_health_is_open(client):
    assert client.get("/health").status_code == 200