import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import morning_email  # noqa: E402


def test_summary_lists_red_first_and_sends_nothing_without_settings(monkeypatch):
    latest = {"ran_at": "2026-12-16T00:00:00+00:00", "rows": [
        {"Company": "a.com.au", "Check": "Outage Radar", "Level": "ok", "Result": "Online, 90 ms"},
        {"Company": "a.com.au", "Check": "Back-Door Finder", "Level": "high", "Result": "1 risky"}]}
    subject, text, html = morning_email.build(latest, [latest])
    assert "1 thing(s) to fix first" in subject
    assert text.index("Back-Door Finder") < text.index("Outage Radar")
    for k in ("EMAIL_TO", "SMTP_USER", "SMTP_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    assert morning_email.send(subject, text, html) is False


def test_no_results():
    subject, text, _ = morning_email.build(None, [])
    assert "no results yet" in subject
