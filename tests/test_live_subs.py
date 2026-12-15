import requests

from ezintel import checks


class R:
    def __init__(self, url, code):
        self.url, self.status_code = url, code


def _fake(monkeypatch, code=200, html="", final=None, resolves=True):
    monkeypatch.setattr(checks, "resolve", lambda d: "1.2.3.4" if resolves else None)
    monkeypatch.setattr(checks, "_fetch_page", lambda d, max_bytes=0: (R(final or f"https://{d}/", code), html, "https"))


def test_gone(monkeypatch):
    _fake(monkeypatch, resolves=False)
    assert checks.check_subdomain_live("old.example.com", "example.com")["Status"] == "Gone"


def test_error_page_hidden(monkeypatch):
    _fake(monkeypatch, code=404)
    out = checks.check_subdomain_live("test.example.com", "example.com")
    assert out["Status"] == "Error page" and not out["Live"]


def test_takeover(monkeypatch):
    _fake(monkeypatch, code=404, html="<h1>There isn't a GitHub Pages site here.</h1>")
    out = checks.check_subdomain_live("blog.example.com", "example.com")
    assert out["Level"] == "high" and out["Live"]


def test_live_login(monkeypatch):
    _fake(monkeypatch, html='<title>Staff</title><form><input type="password"></form>')
    out = checks.check_subdomain_live("portal.example.com", "example.com")
    assert out["Status"] == "Live login page" and out["Level"] == "high"


def test_redirect_to_main(monkeypatch):
    _fake(monkeypatch, final="https://example.com/")
    assert checks.check_subdomain_live("shop.example.com", "example.com")["Status"] == "Goes to main site"


def test_not_answering(monkeypatch):
    monkeypatch.setattr(checks, "resolve", lambda d: "1.2.3.4")

    def boom(d, max_bytes=0):
        raise requests.ConnectionError()
    monkeypatch.setattr(checks, "_fetch_page", boom)
    assert not checks.check_subdomain_live("vpn.example.com", "example.com")["Live"]
