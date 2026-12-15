from ezintel import verify


def test_code_is_stable_and_per_site():
    assert verify.code_for("https://www.Example.com/") == verify.code_for("example.com")
    assert verify.code_for("example.com") != verify.code_for("example.org")
    assert verify.txt_record("example.com").startswith("ezintel-verify=ez-")


def test_check_finds_meta_tag(monkeypatch):
    code = verify.code_for("example.com")
    monkeypatch.setattr(verify, "_dns", lambda d, c: False)
    pages = {"https://example.com/": f'<html><head><meta name="ezintel-verify" content="{code}"></head>'}
    monkeypatch.setattr(verify, "_get", lambda url: pages.get(url, ""))
    assert verify.check("example.com") == "page tag"
    pages.clear()
    assert verify.check("example.com") is None
