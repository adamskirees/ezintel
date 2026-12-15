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
