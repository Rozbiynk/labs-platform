import sys
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server"))
sys.path.insert(0, str(ROOT / "tools"))

import export_labs  # noqa: E402
from app.auth import AccessVerifier  # noqa: E402
from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

TEAM = "example.cloudflareaccess.com"
AUD = "test-aud"


class _Key:
    def __init__(self, key):
        self.key = key


class FakeJWKS:
    def __init__(self, public_key):
        self.public_key = public_key

    def get_signing_key_from_jwt(self, token):
        return _Key(self.public_key)


@pytest.fixture(scope="session")
def rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def make_token(rsa_key):
    def make(aud=AUD, exp_in=300, iss=f"https://{TEAM}", key=None):
        now = int(time.time())
        claims = {"aud": [aud], "iss": iss, "iat": now, "exp": now + exp_in, "email": "owner@example.com"}
        return jwt.encode(claims, key or rsa_key, algorithm="RS256")
    return make


@pytest.fixture
def settings(tmp_path):
    labs_json = tmp_path / "labs.json"
    export_labs.write_json(labs_json, export_labs.export(ROOT / "labs"))
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<h1>labs</h1>", encoding="utf-8")
    return Settings(db_path=tmp_path / "labs.db", labs_json=labs_json, site_dir=site,
                    team_domain=TEAM, aud=AUD, auth_disabled=False)


@pytest.fixture
def app(settings, rsa_key):
    verifier = AccessVerifier(TEAM, AUD, jwks_client=FakeJWKS(rsa_key.public_key()))
    return create_app(settings, verifier)


@pytest.fixture
def client(app, make_token):
    c = TestClient(app)
    c.headers["Cf-Access-Jwt-Assertion"] = make_token()
    return c
