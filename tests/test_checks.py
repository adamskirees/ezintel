from ezintel import checks
from ezintel.checks import Finding, ScanResult


def test_clean_domain():
    assert checks.clean_domain("https://www.Example.com/path?x=1") == "www.example.com"
    assert checks.clean_domain("http://user@site.com.au:8080/") == "site.com.au"
    assert checks.clean_domain("  bunnings.com.au ") == "bunnings.com.au"


def test_rate_subdomain():
    assert checks.rate_subdomain("admin.example.com") == "🔴 High Risk"
    assert checks.rate_subdomain("staging.example.com") == "🟡 Medium Risk"
    assert checks.rate_subdomain("www.example.com") == "🟢 Normal"
    # the brand name itself must not trigger a risk word
    assert checks.rate_subdomain("www.devlabs.com") == "🟢 Normal"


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
    rows = [{"Subdomain": "admin.x.com", "Risk Badge": "🔴 High Risk"}]
    assert checks.subdomain_findings(rows)[0].level == "high"
    assert checks.subdomain_findings([])[0].level == "ok"
