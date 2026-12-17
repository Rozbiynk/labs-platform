from dataclasses import replace

from fastapi.testclient import TestClient

from app.main import create_app


def result(lab="1.1", points=None, **kw):
    ids = {"tree": 20, "applog": 15, "hidden": 10, "copy_move": 20, "found": 15, "answers": 20}
    points = points or ids
    checks = [{"id": k, "ok": v == ids[k], "points": v, "message": "" if v == ids[k] else "подсказка"}
              for k, v in points.items()]
    body = {"lab_id": lab, "score": sum(points.values()), "max_score": 100, "passed": True,
            "checks": checks, "client_version": "0.1.0", "hostname": "lab-pc"}
    body.update(kw)
    return body


def test_labs(client):
    r = client.get("/api/labs")
    assert r.status_code == 200
    ids = [l["id"] for l in r.json()["labs"]]
    assert ids == ["1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7"]


def test_lab_checks(client):
    r = client.get("/api/labs/1.3/checks")
    assert r.status_code == 200
    assert [c["id"] for c in r.json()["checks"]][0] == "user"
    assert client.get("/api/labs/9.9/checks").status_code == 404


def test_post_and_progress(client):
    r = client.post("/api/results", json=result())
    assert r.status_code == 201, r.text
    assert r.json()["passed"] is True
    partial = {"tree": 20, "applog": 0, "hidden": 10, "copy_move": 0, "found": 15, "answers": 7}
    r = client.post("/api/results", json=result(points=partial, passed=True))
    assert r.status_code == 201
    assert r.json()["passed"] is False  # 52 < 70: сервер пересчитывает зачёт сам

    prog = {l["id"]: l for l in client.get("/api/progress").json()["labs"]}
    assert prog["1.1"]["best_score"] == 100
    assert prog["1.1"]["attempts"] == 2
    assert prog["1.1"]["passed"] is True
    assert prog["1.1"]["last_ts"]
    assert prog["1.2"] == {**prog["1.2"], "best_score": None, "attempts": 0, "passed": False}

    hist = client.get("/api/attempts", params={"lab": "1.1"}).json()["attempts"]
    assert [a["score"] for a in hist] == [52, 100]
    assert hist[0]["checks"][1] == {"id": "applog", "ok": False, "points": 0, "message": "подсказка"}


def test_post_validation(client):
    bad = [
        result(lab="9.9"),
        result(max_score=50),
        result(score=99),
        result(lab="1.2"),  # чужие id проверок
        result(points={"tree": 25, "applog": 15, "hidden": 10, "copy_move": 20, "found": 15, "answers": 15}),
        {**result(), "hostname": "x" * 65},
        {"lab_id": "1.1"},
    ]
    for body in bad:
        assert client.post("/api/results", json=body).status_code == 422, body


def test_body_limit(client):
    body = result()
    body["checks"][0]["message"] = "x" * (300 * 1024)
    r = client.post("/api/results", json=body)
    assert r.status_code == 413


def test_auth_required(app, make_token, rsa_key):
    from cryptography.hazmat.primitives.asymmetric import rsa
    c = TestClient(app)
    assert c.get("/healthz").status_code == 200
    for path in ("/", "/api/labs", "/api/progress"):
        assert c.get(path).status_code == 401
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    for tok in (make_token(aud="other"), make_token(exp_in=-120), make_token(iss="https://evil.example"),
                make_token(key=other), "garbage"):
        assert c.get("/api/labs", headers={"Cf-Access-Jwt-Assertion": tok}).status_code == 401
    ok = c.get("/", headers={"Cf-Access-Jwt-Assertion": make_token()})
    assert ok.status_code == 200 and "labs" in ok.text


def test_auth_disabled_only_localhost(settings, tmp_path):
    s = replace(settings, team_domain="", aud="", auth_disabled=True)
    app = create_app(s)
    assert TestClient(app, client=("127.0.0.1", 5000)).get("/api/labs").status_code == 200
    assert TestClient(app, client=("172.18.0.3", 5000)).get("/api/labs").status_code == 401


def test_unconfigured_rejects(settings):
    app = create_app(replace(settings, team_domain="", aud=""))
    assert TestClient(app).get("/api/labs", headers={"Cf-Access-Jwt-Assertion": "x"}).status_code == 401


def test_security_headers(client):
    for path in ("/", "/api/labs"):
        r = client.get(path)
        assert r.status_code == 200
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["cross-origin-resource-policy"] == "same-origin"
    assert "Sec-Fetch-Site" in client.get("/api/labs").headers["vary"]
    # и на отказах Access тоже
    r = TestClient(client.app).get("/api/labs")
    assert r.status_code == 401 and r.headers["x-frame-options"] == "DENY"


def test_fetch_metadata(client):
    cross = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty"}
    assert client.get("/api/progress", headers=cross).status_code == 403
    assert client.post("/api/results", json={}, headers=cross).status_code == 403
    # без токена Access ответ тот же — отказ раньше проверки
    assert TestClient(client.app).get("/api/progress", headers=cross).status_code == 403
    assert client.get("/api/progress", headers={**cross, "Sec-Fetch-Site": "same-site"}).status_code == 403
    for site in ("same-origin", "none"):
        assert client.get("/api/progress", headers={**cross, "Sec-Fetch-Site": site}).status_code == 200
    nav = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
    assert client.get("/api/progress", headers=nav).status_code == 200
    assert client.get("/api/progress").status_code == 200  # CLI: заголовков нет
    assert client.get("/", headers=cross).status_code == 200  # статика не трогается


def test_cache_control():
    from app.main import cache_control
    assert cache_control("/assets/javascripts/bundle.c21346df.min.js").endswith("immutable")
    assert cache_control("/assets/stylesheets/main.57a0d79d.min.css").endswith("immutable")
    assert cache_control("/assets/dashboard.js") == "no-cache"
    assert cache_control("/dashboard/") == "no-cache"
    assert cache_control("/api/progress") == "private, no-cache"


def test_cache_header(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/api/labs").headers["cache-control"] == "private, no-cache"
