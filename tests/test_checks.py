from ezintel import checks
from ezintel.checks import Finding, ScanResult


def test_clean_domain():
    assert checks.clean_domain("https://www.Example.com/path?x=1") == "www.example.com"
    assert checks.clean_domain("http://user@site.com.au:8080/") == "site.com.au"
    assert checks.clean_domain("  bunnings.com.au ") == "bunnings.com.au"


def test_rate_subdomain():
    assert checks.rate_subdomain("admin.example.com") == "high"
    assert checks.rate_subdomain("staging.example.com") == "med"
    assert checks.rate_subdomain("www.example.com") == "ok"
    # the brand name itself must not trigger a risk word
    assert checks.rate_subdomain("www.devlabs.com") == "ok"


def test_grade():
    r = ScanResult("x")
    assert r.grade == "A"
    r.findings.append(Finding("med", "t", "w"))
    assert r.grade == "B"
    r.findings.append(Finding("high", "t", "w"))
    assert r.grade == "D"


def test_lookalikes():
    names = checks.lookalike_domains("auspost.com.au")
    assert "ausp0st.com.au" in names
    assert "auspost-login.com" in names
    assert "auspost.com.au" not in names
    assert len(names) == len(set(names))


def test_mask_email():
    assert checks.mask_email("jane.doe@corp.com") == "j***@corp.com"


def test_subdomain_findings():
    rows = [{"Subdomain": "admin.x.com", "Level": "high"}]
    assert checks.subdomain_findings(rows)[0].level == "high"
    assert checks.subdomain_findings([])[0].level == "ok"


class _FakeResp:
    def __init__(self, url, status=200):
        self.url, self.status_code = url, status


def _inspect(monkeypatch, html, url="https://ausp0st.com.au/", status=200, fail=False):
    import requests

    def fake_fetch(domain, max_bytes=500_000):
        if fail:
            raise requests.ConnectionError("refused")
        return _FakeResp(url, status), html, "https"

    monkeypatch.setattr(checks, "_fetch_page", fake_fetch)
    return checks.inspect_site("ausp0st.com.au", "auspost.com.au")


def test_inspect_no_website(monkeypatch):
    assert _inspect(monkeypatch, "", fail=True)["verdict"].startswith("Registered")


def test_inspect_redirects_to_brand(monkeypatch):
    assert _inspect(monkeypatch, "<p>hi</p>", url="https://auspost.com.au/")["level"] == "ok"


def test_inspect_phishing(monkeypatch):
    html = ("<title>AusPost</title><p>Auspost parcel: delivery fee unpaid. Verify your account.</p>"
            "<form><input type='password'></form>")
    r = _inspect(monkeypatch, html)
    assert r["level"] == "high" and r["has_login_form"]


def test_inspect_parked(monkeypatch):
    assert _inspect(monkeypatch, "<p>This domain is for sale! Buy this domain today.</p>")["verdict"].startswith("Parked")


def test_inspect_empty(monkeypatch):
    assert _inspect(monkeypatch, "<title>x</title><script>lots of js</script><p>Coming soon</p>")["verdict"].startswith("Empty")


def test_inspect_unrelated(monkeypatch):
    html = "<p>" + "We sell handmade pottery in Hobart. " * 20 + "</p>"
    assert _inspect(monkeypatch, html)["verdict"].startswith("Real website")


def test_screenshot_url():
    u = checks.screenshot_url("https://ausp0st.com.au/login?x=1")
    assert u.startswith("https://s.wordpress.com/mshots/v1/https%3A%2F%2Fausp0st.com.au%2Flogin%3Fx%3D1")


def test_find_game():
    from ezintel.games import find_game
    assert find_game("minecraft")[0][0] == "Minecraft"
    assert find_game("CoD")[0][0] == "Call of Duty"
    assert find_game("valorant")[0][1] == "https://playvalorant.com"
    assert find_game("minecraf")[0][0] == "Minecraft"
    assert find_game("https://www.example-game.com/play")[0] == ("www.example-game.com", "https://www.example-game.com")
    assert find_game("zzzzqqq") == (None, [])


def test_access_codes(monkeypatch):
    from ezintel import access
    monkeypatch.setenv("EZINTEL_ACCESS_CODES", "alpha-123, beta-456")
    assert access.check_code("alpha-123")
    assert access.check_code(" beta-456 ")
    assert not access.check_code("alpha")
    assert not access.check_code("")


def test_billing(monkeypatch):
    from ezintel import billing
    monkeypatch.setenv("STRIPE_PAYMENT_LINK", "https://buy.stripe.com/test_abc")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "rk_test_x")
    monkeypatch.setenv("EZINTEL_FREE_CODES", "FRIEND-2026,vip")
    assert billing.checkout_url("Smith & Co Plumbing", "a@b.com") == \
        "https://buy.stripe.com/test_abc?client_reference_id=Smith_Co_Plumbing&prefilled_email=a%40b.com"
    assert billing.check_free_code("friend-2026") and billing.check_free_code("VIP")
    assert not billing.check_free_code("nope") and not billing.check_free_code("")

    monkeypatch.setattr(billing, "has_active_subscription", lambda e: e == "boss@shop.com")
    p = billing.make_pass("Boss@Shop.com")
    assert billing.check_pass(p) == "boss@shop.com"
    assert billing.check_pass(p[:-1] + ("0" if p[-1] != "0" else "1")) is None  # tampered
    assert billing.check_pass(billing.make_pass("other@shop.com")) is None  # not subscribed

    monkeypatch.setattr(billing, "_get", lambda path, params=None: {
        "status": "complete", "payment_status": "paid",
        "customer_details": {"email": "boss@shop.com"}, "client_reference_id": "Smith_Co"})
    assert billing.verify_checkout("cs_test_abc123") == {"email": "boss@shop.com", "business": "Smith Co"}
    assert billing.verify_checkout("not-a-session") is None


def test_owner_codes(monkeypatch):
    from ezintel import access, owner_codes
    monkeypatch.setattr(owner_codes, "ROUNDS", 1000)
    monkeypatch.setattr(owner_codes, "OWNER_CODE_HASHES", [owner_codes.make_entry("Blue Kangaroo jumps  twice")])
    assert owner_codes.check("blue kangaroo jumps twice")
    assert access.check_code("  BLUE kangaroo jumps twice ")
    assert not owner_codes.check("blue kangaroo")


def test_permanent_history_keeps_only_status_checks(monkeypatch):
    import base64
    import json as _json
    from ezintel import permanent, overnight

    permanent._pending.clear()
    permanent.keep("Sketchy Link", "http://x", "2026-12-15T00:00:00+00:00", [{"level": "high"}])
    permanent.keep("Outage Radar", "bunnings.com.au", "2026-12-15T00:00:00+00:00", [{"level": "ok", "ms": 412}])
    assert len(permanent._pending) == 1

    saved = {}

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._b, self.ok = code, body or {}, 200 <= code < 300

        def json(self):
            return self._b

    monkeypatch.setattr(overnight, "_token", lambda: "t")
    monkeypatch.setattr(permanent.requests, "get", lambda *a, **k: R(404))

    def put(url, json=None, **k):
        saved[url] = base64.b64decode(json["content"]).decode()
        return R(201)

    monkeypatch.setattr(permanent.requests, "put", put)
    assert permanent.flush()
    (url, text), = saved.items()
    assert url.endswith("app-history/2026-12.jsonl")
    assert _json.loads(text.strip())["ms"] == 412
    assert permanent._pending == []

    local = [{"ts": "a", "kind": "Outage Radar", "target": "x"}]
    assert len(permanent.merge(local, local + [{"ts": "b", "kind": "Outage Radar", "target": "x"}])) == 2
