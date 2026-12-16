import io

from ezintel import quiz, sketchy


def test_scam_text_flags_parcel_scam():
    r = sketchy.check_text("AusPost: parcel on hold, pay $2.95 fee within 24 hours: auspost-help.top/pay")
    assert r.level == "high" and any("auspost-help.top" in why for _, why in r.reasons)


def test_normal_text_is_ok():
    assert sketchy.check_text("Are we still on for soccer at 4?").level == "ok"


def test_qr_round_trip():
    import qrcode
    buf = io.BytesIO()
    qrcode.make("https://example.com/x").save(buf, format="PNG")
    assert sketchy.read_qr(buf.getvalue()) == ["https://example.com/x"]
    assert sketchy.qr_kind("https://example.com/x") == "link"
    assert sketchy.qr_kind("WIFI:S:home;;") == "wifi"


def test_quiz_badges():
    assert quiz.badge(len(quiz.QUESTIONS), len(quiz.QUESTIONS))[0] == "Scam Smasher Legend"
    assert quiz.badge(0, 10)[0] == "Scam Spotter in Training"
    assert all(len(q) == 4 for q in quiz.QUESTIONS)


def test_shop_checker_flags_new_shop_without_contacts(monkeypatch):
    from ezintel import checks

    class R:
        url, status_code = "https://cheap.shop/", 200
    monkeypatch.setattr(checks, "resolve", lambda d: "1.2.3.4")
    monkeypatch.setattr(checks, "domain_age_days", lambda d: 12)
    monkeypatch.setattr(checks, "_fetch_page", lambda d, max_bytes=0: (
        R(), "<title>Sneakers</title><p>Closing down! 80% off everything. Bank transfer only.</p>", "https"))
    res = sketchy.check_shop("cheap.shop")
    assert res["level"] == "high"
