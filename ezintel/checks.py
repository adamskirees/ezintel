"""Passive security checks used by the EZIntel dashboard.

Every check here either reads public records (certificate transparency logs,
DNS, WHOIS, public breach lists) or makes the same single request an ordinary
browser makes when it opens a home page. Nothing here probes, brute-forces or
attacks a site.
"""

from __future__ import annotations

import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from urllib.parse import quote

import requests

USER_AGENT = "EZIntel-PassiveScanner/1.0 (+passive checks only)"
HTTP_TIMEOUT = 10

HIGH_RISK_WORDS = ["admin", "login", "portal", "vpn", "db", "backup", "jenkins", "phpmyadmin", "cpanel"]
MED_RISK_WORDS = ["test", "dev", "staging", "uat", "beta", "internal", "old", "demo"]
GAMER_BAIT_WORDS = ["robux", "vbucks", "v-bucks", "nitro", "steam", "gift", "free", "claim", "login", "giveaway", "skins"]

SECURITY_HEADERS = {
    "strict-transport-security": ("med", "Tells browsers to always use the padlock (HTTPS)."),
    "content-security-policy": ("med", "Limits which scripts can run, blocking many injection attacks."),
    "x-frame-options": ("low", "Stops other sites from hiding your page inside theirs (clickjacking)."),
    "x-content-type-options": ("low", "Stops browsers guessing file types in risky ways."),
    "referrer-policy": ("low", "Controls how much of your page address is shared with other sites."),
    "permissions-policy": ("low", "Limits access to camera, microphone and location."),
}


@dataclass
class Finding:
    level: str  # "high", "med", "low" or "ok"
    title: str
    what_happened: str
    easy_fix: str = ""
    category: str = "general"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ScanResult:
    target: str
    findings: list[Finding] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    @property
    def counts(self) -> dict:
        out = {"high": 0, "med": 0, "low": 0, "ok": 0}
        for f in self.findings:
            out[f.level] = out.get(f.level, 0) + 1
        return out

    @property
    def grade(self) -> str:
        c = self.counts
        if c["high"] >= 2:
            return "F"
        if c["high"] == 1:
            return "D"
        if c["med"] >= 3:
            return "C"
        if c["med"] >= 1:
            return "B"
        return "A"


def clean_domain(raw: str) -> str:
    """Turn 'https://www.Example.com/path?x=1' into 'www.example.com'."""
    d = (raw or "").strip().lower()
    for prefix in ("https://", "http://"):
        if d.startswith(prefix):
            d = d[len(prefix):]
    d = d.split("/")[0].split("?")[0].split("#")[0]
    d = d.split("@")[-1].split(":")[0]
    return d.strip(".")


def _session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


# ---------------------------------------------------------------------------
# Website checks
# ---------------------------------------------------------------------------

def resolve(domain: str) -> str | None:
    try:
        return socket.gethostbyname(domain)
    except (socket.gaierror, UnicodeError):
        return None


def check_tls_certificate(domain: str) -> list[Finding]:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((domain, 443), timeout=HTTP_TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=domain) as tls:
                cert = tls.getpeercert()
                version = tls.version()
    except ssl.SSLCertVerificationError as e:
        return [Finding("high", "Padlock certificate is not trusted",
                        f"Browsers will show a security warning: {e.verify_message}.",
                        "Renew or reissue the SSL/TLS certificate (Let's Encrypt is free).", "tls")]
    except (OSError, ssl.SSLError) as e:
        return [Finding("high", "No working HTTPS padlock",
                        f"We couldn't open a secure connection on port 443 ({type(e).__name__}).",
                        "Turn on HTTPS with a valid certificate from your host or Let's Encrypt.", "tls")]

    findings = []
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(cert["notAfter"]), tz=timezone.utc)
    days_left = (expires - datetime.now(timezone.utc)).days
    if days_left < 0:
        findings.append(Finding("high", "Padlock certificate has expired",
                                f"It expired {abs(days_left)} days ago.", "Renew the certificate today.", "tls"))
    elif days_left < 14:
        findings.append(Finding("med", f"Padlock certificate expires in {days_left} days",
                                f"Expiry date: {expires:%d %b %Y}.", "Renew it now or turn on auto-renewal.", "tls"))
    else:
        findings.append(Finding("ok", "Padlock certificate is valid",
                                f"Trusted certificate, expires {expires:%d %b %Y} ({days_left} days).", category="tls"))
    if version in ("TLSv1", "TLSv1.1"):
        findings.append(Finding("med", f"Old encryption version ({version})",
                                "This version is retired and has known weaknesses.",
                                "Ask your host to allow TLS 1.2 and 1.3 only.", "tls"))
    return findings


def check_http(domain: str) -> tuple[list[Finding], dict]:
    """One normal page visit: redirect to HTTPS, security headers, version leaks."""
    findings: list[Finding] = []
    s = _session()
    info: dict = {}

    try:
        r = s.get(f"http://{domain}", timeout=HTTP_TIMEOUT, allow_redirects=True)
        if not r.url.startswith("https://"):
            findings.append(Finding("med", "Plain HTTP doesn't redirect to HTTPS",
                                    "Visitors typing your address may land on an unencrypted page.",
                                    "Add a permanent (301) redirect from http:// to https://.", "http"))
    except requests.RequestException:
        pass  # many sites don't listen on port 80 at all, which is fine

    try:
        start = time.time()
        r = s.get(f"https://{domain}", timeout=HTTP_TIMEOUT, allow_redirects=True)
        info["response_ms"] = round((time.time() - start) * 1000)
        info["status"] = r.status_code
    except requests.RequestException as e:
        findings.append(Finding("high", "Website didn't respond over HTTPS",
                                f"{type(e).__name__} when loading https://{domain}.",
                                "Check the site is up and the certificate is valid.", "http"))
        return findings, info

    headers = {k.lower(): v for k, v in r.headers.items()}
    missing = [h for h in SECURITY_HEADERS if h not in headers]
    for h in missing:
        level, why = SECURITY_HEADERS[h]
        findings.append(Finding(level, f"Missing safety header: {h}", why,
                                f"Ask your web developer or host to add the '{h}' header.", "headers"))
    if not missing:
        findings.append(Finding("ok", "All recommended safety headers present", "Nice work!", category="headers"))

    for h in ("server", "x-powered-by", "x-aspnet-version"):
        val = headers.get(h, "")
        if any(ch.isdigit() for ch in val):
            findings.append(Finding("low", f"Software version shown publicly ({h}: {val})",
                                    "Attackers use version numbers to look up known bugs.",
                                    f"Hide or shorten the '{h}' header.", "headers"))

    for cookie in r.cookies:
        if not cookie.secure:
            findings.append(Finding("low", f"Cookie '{cookie.name}' isn't marked Secure",
                                    "It could be sent over an unencrypted connection.",
                                    "Set the Secure flag on all cookies.", "headers"))
    return findings, info


def check_email_security(domain: str) -> list[Finding]:
    """SPF and DMARC stop scammers sending email that looks like it's from you."""
    try:
        import dns.resolver
    except ImportError:
        return []
    base = domain[4:] if domain.startswith("www.") else domain
    findings = []

    def txt(name: str) -> list[str]:
        try:
            return [b"".join(rr.strings).decode(errors="ignore") for rr in dns.resolver.resolve(name, "TXT", lifetime=8)]
        except Exception:
            return []

    spf = [t for t in txt(base) if t.lower().startswith("v=spf1")]
    dmarc = [t for t in txt(f"_dmarc.{base}") if t.lower().startswith("v=dmarc1")]

    if not spf:
        findings.append(Finding("med", "No SPF email record",
                                "Anyone can send email pretending to be from this domain.",
                                "Add an SPF TXT record listing your real mail senders.", "email"))
    if not dmarc:
        findings.append(Finding("med", "No DMARC email record",
                                "Inboxes have no instructions for handling fake emails from this domain.",
                                "Add a DMARC record, starting with p=none and moving to p=quarantine.", "email"))
    elif "p=none" in dmarc[0].replace(" ", "").lower():
        findings.append(Finding("low", "DMARC is in monitor-only mode (p=none)",
                                "Fake emails are reported but still delivered.",
                                "Move to p=quarantine or p=reject once reports look clean.", "email"))
    if spf and dmarc and not findings:
        findings.append(Finding("ok", "Email anti-spoofing (SPF + DMARC) set up", "Good protection against fake emails.",
                                category="email"))
    return findings


def domain_age_days(domain: str) -> int | None:
    try:
        import whois
        info = whois.whois(domain)
        created = info.creation_date
        if isinstance(created, list):
            created = min(c for c in created if c)
        if not created:
            return None
        return (datetime.now() - created.replace(tzinfo=None)).days
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Back-Door Finder: certificate transparency logs (public)
# ---------------------------------------------------------------------------

def rate_subdomain(name: str) -> str:
    labels = name.lower().split(".")
    words = "-".join(labels[:-2]) if len(labels) > 2 else ""
    if any(w in words for w in HIGH_RISK_WORDS):
        return "high"
    if any(w in words for w in MED_RISK_WORDS):
        return "med"
    return "ok"


def find_subdomains(domain: str, limit: int = 500) -> list[dict]:
    """Read crt.sh's public certificate log for *.domain."""
    url = f"https://crt.sh/?q={quote('%.' + domain)}&output=json"
    # crt.sh is free and often busy, so try a few times before giving up.
    for attempt in range(3):
        try:
            r = _session().get(url, timeout=45)
            r.raise_for_status()
            break
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    rows, seen = [], set()
    for entry in sorted(r.json(), key=lambda x: x.get("entry_timestamp") or "", reverse=True):
        for name in (entry.get("name_value") or "").split("\n"):
            name = name.strip().lower().lstrip("*.")
            if not name or name in seen or not name.endswith(domain):
                continue
            seen.add(name)
            rows.append({"Subdomain": name,
                         "Logged Date": (entry.get("entry_timestamp") or "")[:10],
                         "Level": rate_subdomain(name)})
            if len(rows) >= limit:
                return rows
    return rows


def subdomain_findings(rows: list[dict]) -> list[Finding]:
    high = [r["Subdomain"] for r in rows if r["Level"] == "high"]
    med = [r["Subdomain"] for r in rows if r["Level"] == "med"]
    out = []
    if high:
        out.append(Finding("high", f"{len(high)} sensitive-sounding subdomains in public logs",
                           "Login/admin style addresses are listed publicly, e.g. " + ", ".join(high[:3]) + ".",
                           "Confirm each one needs to be online, uses strong passwords and MFA, or put it behind a VPN.",
                           "subdomains"))
    if med:
        out.append(Finding("med", f"{len(med)} test/dev subdomains in public logs",
                           "Test sites are often forgotten and left unpatched, e.g. " + ", ".join(med[:3]) + ".",
                           "Shut down old test sites or restrict them to staff only.", "subdomains"))
    if not high and not med:
        out.append(Finding("ok", "No risky-sounding subdomains found", "Public certificate records look clean.",
                           category="subdomains"))
    return out


# ---------------------------------------------------------------------------
# Full website scan
# ---------------------------------------------------------------------------

def scan_website(domain: str, include_subdomains: bool = True) -> ScanResult:
    domain = clean_domain(domain)
    result = ScanResult(target=domain)
    ip = resolve(domain)
    if not ip:
        result.findings.append(Finding("high", "Domain doesn't resolve",
                                       "This address doesn't point to any server.",
                                       "Check the spelling, or your DNS settings.", "dns"))
        return result
    result.extra["ip"] = ip
    result.findings += check_tls_certificate(domain)
    http_findings, info = check_http(domain)
    result.findings += http_findings
    result.extra.update(info)
    result.findings += check_email_security(domain)
    if include_subdomains:
        try:
            rows = find_subdomains(domain[4:] if domain.startswith("www.") else domain)
            result.extra["subdomains"] = rows
            result.findings += subdomain_findings(rows)
        except Exception as e:
            result.extra["subdomain_error"] = str(e)
    order = {"high": 0, "med": 1, "low": 2, "ok": 3}
    result.findings.sort(key=lambda f: order.get(f.level, 9))
    return result


# ---------------------------------------------------------------------------
# Scam Hunter: lookalike ("evil twin") domains
# ---------------------------------------------------------------------------

HOMOGLYPHS = {"o": "0", "l": "1", "i": "1", "e": "3", "a": "4", "s": "5"}
SCAM_SUFFIXES = ["-login", "-help", "-support", "-rewards", "-giftcard", "-track", "-parcel", "-secure", "-verify"]
ALT_TLDS = ["com", "net", "org", "com.au", "net.au", "info", "online", "shop", "site", "xyz"]
SCAM_PREFIXES = ["my-", "secure-", "login-", "help-", "au-"]
EXTRA_TLDS = ["co", "au", "app", "store", "top", "live", "click", "link", "support", "help", "org.au", "io", "biz"]
KEY_NEIGHBOURS = {"a": "sq", "b": "vn", "c": "xv", "d": "sf", "e": "wr", "f": "dg", "g": "fh", "h": "gj",
                  "i": "uo", "j": "hk", "k": "jl", "l": "k", "m": "n", "n": "bm", "o": "ip", "p": "o",
                  "q": "w", "r": "et", "s": "ad", "t": "ry", "u": "yi", "v": "cb", "w": "qe", "x": "zc",
                  "y": "tu", "z": "x"}


def lookalike_domains(domain: str, max_count: int = 60) -> list[str]:
    domain = clean_domain(domain)
    if domain.startswith("www."):
        domain = domain[4:]
    parts = domain.split(".")
    if len(parts) >= 3 and parts[-2] in ("com", "net", "org", "gov", "edu"):
        brand, tld = ".".join(parts[:-2]), ".".join(parts[-2:])
    else:
        brand, tld = ".".join(parts[:-1]), parts[-1]

    cands: list[str] = []
    for i, ch in enumerate(brand):
        if ch in HOMOGLYPHS:
            cands.append(brand[:i] + HOMOGLYPHS[ch] + brand[i + 1:] + "." + tld)
    for i in range(len(brand) - 1):  # swapped neighbouring letters
        swapped = brand[:i] + brand[i + 1] + brand[i] + brand[i + 2:]
        if swapped != brand:
            cands.append(swapped + "." + tld)
    for i in range(len(brand)):  # missing letter
        if len(brand) > 3:
            cands.append(brand[:i] + brand[i + 1:] + "." + tld)
    for suffix in SCAM_SUFFIXES:
        cands.append(brand + suffix + ".com")
    for alt in ALT_TLDS:
        if alt != tld:
            cands.append(brand + "." + alt)
    # Extra spellings, used when the slider asks for more than the classics above.
    for suffix in SCAM_SUFFIXES:  # the same scam words on the brand's own ending (e.g. .com.au)
        cands.append(brand + suffix + "." + tld)
    for prefix in SCAM_PREFIXES:
        cands.append(prefix + brand + "." + tld)
        cands.append(prefix + brand + ".com")
    for i in range(len(brand)):  # doubled letter
        if brand[i].isalpha():
            cands.append(brand[:i + 1] + brand[i] + brand[i + 1:] + "." + tld)
    for i, ch in enumerate(brand):  # a neighbouring key pressed by mistake
        for wrong in KEY_NEIGHBOURS.get(ch, ""):
            cands.append(brand[:i] + wrong + brand[i + 1:] + "." + tld)
    for i in range(2, len(brand) - 1):  # a dash in the middle
        if brand[i - 1] != "-" and brand[i] != "-":
            cands.append(brand[:i] + "-" + brand[i:] + "." + tld)
    for alt in EXTRA_TLDS:
        if alt != tld:
            cands.append(brand + "." + alt)

    out, seen = [], {domain}
    for c in cands:
        if c not in seen and not c.startswith(".") and "-." not in c:
            seen.add(c)
            out.append(c)
    return out[:max_count]


def hunt_lookalikes(domain: str, max_count: int = 60) -> list[dict]:
    names = lookalike_domains(domain, max_count)
    with ThreadPoolExecutor(max_workers=16) as pool:
        ips = list(pool.map(resolve, names))
    return [{"Lookalike": n, "Active": ip is not None, "IP": ip or ""} for n, ip in zip(names, ips)]


def takedown_report(fake: str, ip: str, brand: str) -> str:
    return (
        f"Subject: Phishing/Impersonation Takedown Request - {fake}\n\n"
        f"Hello Abuse Team,\n\n"
        f"The domain {fake} (IP: {ip}) was detected by EZIntel on {datetime.now():%Y-%m-%d} "
        f"and appears to impersonate {brand}.\n"
        f"Please investigate and suspend it if it is being used for phishing or fraud.\n\n"
        f"Evidence: DNS resolution of {fake} to {ip}; name closely resembles {brand}.\n"
    )


def check_sketchy_link(raw: str) -> ScanResult:
    domain = clean_domain(raw)
    result = ScanResult(target=domain)
    if any(w in domain for w in GAMER_BAIT_WORDS):
        result.findings.append(Finding("med", "Classic scam bait words spotted",
                                       f"'{domain}' uses words scammers love (free, gift, robux, nitro...).",
                                       "Never type your game, Discord or email password on this site.", "link"))
    ip = resolve(domain)
    if not ip:
        result.findings.append(Finding("ok", "This website doesn't exist (yet)",
                                       "Nobody has switched this address on.", category="link"))
        return result
    result.extra["ip"] = ip
    age = domain_age_days(domain)
    result.extra["age_days"] = age
    if age is None:
        result.findings.append(Finding("med", "Couldn't confirm how old this site is",
                                       "Age records are hidden or unavailable.",
                                       "Be careful. Don't log in or download anything.", "link"))
    elif age < 30:
        result.findings.append(Finding("high", f"Brand-new website ({age} days old)",
                                       "Real game and shopping sites are years old. Scammers make fresh ones.",
                                       "Close the tab and warn your friends not to click it.", "link"))
    elif age < 180:
        result.findings.append(Finding("med", f"Fairly new website ({age} days old)",
                                       "Newer sites deserve extra caution.",
                                       "Check the address carefully before logging in.", "link"))
    else:
        result.findings.append(Finding("ok", f"Website has been around {age} days",
                                       f"Active at IP {ip}. Age alone doesn't make it safe.", category="link"))
    return result


# ---------------------------------------------------------------------------
# Leak checker (XposedOrNot public API, free, no key)
# ---------------------------------------------------------------------------

def check_email_breaches(email: str) -> list[str] | None:
    """Return the list of breach names, [] if none, or raise on API failure."""
    email = email.strip()
    url = f"https://api.xposedornot.com/v1/check-email/{quote(email)}"
    r = _session().get(url, timeout=15)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    data = r.json()
    breaches = data.get("breaches") or [[]]
    return list(breaches[0]) if breaches and isinstance(breaches[0], list) else list(breaches)


def mask_email(email: str) -> str:
    """For public history: 'jane.doe@corp.com' -> 'j***@corp.com'."""
    if "@" not in email:
        return "***"
    user, dom = email.split("@", 1)
    return (user[:1] or "*") + "***@" + dom


# ---------------------------------------------------------------------------
# Status radar
# ---------------------------------------------------------------------------

def ping(url: str) -> tuple[bool, int | None]:
    """(online, response time in ms). A 5xx server error counts as down."""
    start = time.time()
    try:
        r = _session().get(url, timeout=8)
        ms = round((time.time() - start) * 1000)
        return r.status_code < 500, ms
    except requests.RequestException:
        return False, None


def ping_many(urls: list[str]) -> list[tuple[bool, int | None]]:
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(ping, urls))


# ---------------------------------------------------------------------------
# Lookalike follow-through: one normal page visit, no scripts run
# ---------------------------------------------------------------------------

PARKED_MARKERS = [
    "domain is for sale", "domain may be for sale", "buy this domain", "this domain is parked",
    "parked free", "parkingcrew", "sedoparking", "sedo.com", "bodis.com", "dan.com", "afternic",
    "hugedomains", "godaddy.com/domainsearch", "domain parking", "related searches", "is available for purchase",
]
PLACEHOLDER_MARKERS = [
    "coming soon", "under construction", "welcome to nginx", "apache2 ubuntu default page",
    "it works!", "default web site page", "index of /", "cpanel", "website is under maintenance",
]
SCAM_WORDS = ["verify your account", "confirm your details", "payment failed", "parcel", "delivery fee",
              "redelivery", "gift card", "prize", "winner", "suspended", "unusual activity", "update your billing"]


def _brand_word(domain: str) -> str:
    d = clean_domain(domain)
    d = d[4:] if d.startswith("www.") else d
    return d.split(".")[0].split("-")[0]


def _registrable(domain: str) -> str:
    parts = clean_domain(domain).split(".")
    if len(parts) >= 3 and parts[-2] in ("com", "net", "org", "gov", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


class _PageParser:
    """Minimal HTML reader: title, visible text, forms, password boxes. No scripts are run."""

    def __init__(self, html: str):
        from html.parser import HTMLParser

        outer = self
        self.title, self.text, self.forms, self.password_fields, self.links = "", [], 0, 0, 0

        class P(HTMLParser):
            skip = 0
            in_title = False

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag in ("script", "style", "noscript"):
                    self.skip += 1
                elif tag == "title":
                    self.in_title = True
                elif tag == "form":
                    outer.forms += 1
                elif tag == "input" and (a.get("type") or "").lower() == "password":
                    outer.password_fields += 1
                elif tag == "a":
                    outer.links += 1

            def handle_endtag(self, tag):
                if tag in ("script", "style", "noscript") and self.skip:
                    self.skip -= 1
                elif tag == "title":
                    self.in_title = False

            def handle_data(self, data):
                if self.in_title:
                    outer.title += data
                elif not self.skip and data.strip():
                    outer.text.append(data.strip())

        try:
            P().feed(html)
        except Exception:
            pass
        self.title = " ".join(self.title.split())[:150]
        self.visible = " ".join(self.text)


def _fetch_page(domain: str, max_bytes: int = 500_000):
    s = _session()
    last_err = None
    for scheme in ("https", "http"):
        try:
            r = s.get(f"{scheme}://{domain}", timeout=HTTP_TIMEOUT, allow_redirects=True, stream=True)
            body = r.raw.read(max_bytes, decode_content=True) or b""
            r.close()
            return r, body.decode(r.encoding or "utf-8", errors="ignore"), scheme
        except requests.RequestException as e:
            last_err = e
    raise last_err or requests.RequestException("no response")


def inspect_site(domain: str, brand_domain: str) -> dict:
    """Visit a lookalike once (like a browser with scripts off) and judge what's on it.

    Returns a dict with verdict, level ("high", "med", "low" or "ok"), reasons and page details.
    """
    domain = clean_domain(domain)
    brand_reg = _registrable(brand_domain)
    brand_word = _brand_word(brand_domain)
    out = {"domain": domain, "final_url": "", "status": None, "title": "", "words": 0,
           "has_login_form": False, "verdict": "", "level": "low", "reasons": []}

    try:
        r, html, scheme = _fetch_page(domain)
    except requests.RequestException as e:
        out.update(verdict="Registered, but no website", level="low",
                   reasons=[f"The address exists but no web page answered ({type(e).__name__}). "
                            "It could still be used for scam emails, or switched on later."])
        return out

    page = _PageParser(html)
    text_l = (page.visible + " " + page.title).lower()
    html_l = html.lower()
    final_host = clean_domain(r.url)
    out.update(final_url=r.url, status=r.status_code, title=page.title,
               words=len(page.visible.split()), has_login_form=page.password_fields > 0)
    reasons = out["reasons"]
    if scheme == "http":
        reasons.append("No working HTTPS padlock.")

    # 1. Redirects to the real brand: almost always the brand protecting its own name.
    if final_host == brand_reg or final_host.endswith("." + brand_reg):
        out.update(verdict="Owned by the brand (redirects to the official site)", level="ok")
        reasons.append(f"Sends visitors to {r.url}, the official site.")
        return out

    if final_host != domain and _registrable(final_host) != _registrable(domain):
        reasons.append(f"Redirects to a different website: {final_host}.")

    brand_mentioned = brand_word and len(brand_word) > 3 and brand_word in text_l
    scam_hits = [w for w in SCAM_WORDS if w in text_l]

    # 2. Login form or brand + scam wording on a site that isn't the brand: likely phishing.
    if page.password_fields and (brand_mentioned or scam_hits):
        out.update(verdict="Likely phishing: asks for a password", level="high")
        reasons.append("Has a password box" + (f" and mentions '{brand_word}'." if brand_mentioned else "."))
        if scam_hits:
            reasons.append("Uses scam wording: " + ", ".join(scam_hits[:4]) + ".")
        return out
    if brand_mentioned and scam_hits:
        out.update(verdict="Suspicious: uses the brand name with scam wording", level="high")
        reasons.append(f"Mentions '{brand_word}' and uses: " + ", ".join(scam_hits[:4]) + ".")
        return out

    # 3. Parked or for sale.
    if any(m in html_l for m in PARKED_MARKERS):
        out.update(verdict="Parked / for sale", level="low")
        reasons.append("Looks like a domain-parking or for-sale page, not a real business.")
        return out

    # 4. Empty or placeholder.
    if r.status_code >= 400:
        out.update(verdict=f"Error page (HTTP {r.status_code})", level="low")
        reasons.append("The server answered with an error instead of content.")
        return out
    if out["words"] < 40 or any(m in text_l for m in PLACEHOLDER_MARKERS):
        out.update(verdict="Empty or placeholder page", level="low")
        reasons.append(f"Only {out['words']} words of visible text. Could be set up later, so keep watching.")
        return out

    # 5. Real content that isn't the brand.
    if page.password_fields:
        out.update(verdict="Has a login form: check it by hand", level="med")
        reasons.append("Asks for a password but doesn't name the brand. Could be unrelated, or a scam.")
    elif brand_mentioned:
        out.update(verdict="Has content that mentions the brand", level="med")
        reasons.append(f"Mentions '{brand_word}'. Could be a reseller, fan site or impersonation.")
    else:
        out.update(verdict="Real website, probably unrelated", level="low")
        reasons.append(f"{out['words']} words of content that don't mention '{brand_word}'.")
    return out


# ---------------------------------------------------------------------------
# Website previews (screenshots taken by a free public service, so the
# visitor's browser never loads the lookalike site itself)
# ---------------------------------------------------------------------------

def screenshot_url(url: str, width: int = 1280) -> str:
    """WordPress mShots: free, no key. First request queues it, later ones return the picture."""
    return f"https://s.wordpress.com/mshots/v1/{quote(url, safe='')}?w={width}&h={width * 3 // 4}"


_SHOT_CACHE: dict[str, tuple[float, bytes | None]] = {}
_SHOT_TTL = 3600


def _looks_like_real_shot(r: requests.Response) -> bool:
    ctype = r.headers.get("content-type", "")
    # mShots answers with a small "generating" GIF until the picture is ready.
    return r.ok and ctype.startswith("image/") and "gif" not in ctype and len(r.content) > 4000


def fetch_screenshot(url: str, tries: int = 6, wait: float = 3.0, fresh: bool = False) -> bytes | None:
    """Get a screenshot of url as image bytes, fetched by the server.

    The visitor's browser only ever sees the picture, never the site. Tries WordPress
    mShots (waiting while it renders), then thum.io. Results are cached for an hour.
    """
    now = time.time()
    hit = _SHOT_CACHE.get(url)
    if hit and now - hit[0] < _SHOT_TTL and not (fresh and hit[1] is None):
        return hit[1]

    s = _session()
    img = None
    for attempt in range(tries):
        try:
            r = s.get(screenshot_url(url), timeout=15)
            if _looks_like_real_shot(r):
                img = r.content
                break
        except requests.RequestException:
            pass
        if attempt < tries - 1:
            time.sleep(wait)
    if img is None:
        try:
            r = s.get(f"https://image.thum.io/get/width/1280/crop/960/noanimate/{url}", timeout=25)
            if _looks_like_real_shot(r):
                img = r.content
        except requests.RequestException:
            pass
    _SHOT_CACHE[url] = (now, img)
    return img


def fetch_screenshots(urls: list[str]) -> dict[str, bytes | None]:
    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(urls, pool.map(fetch_screenshot, urls)))


# ---------------------------------------------------------------------------
# Back-Door Finder follow-through: which subdomains are actually still running?
# One normal page visit each (scripts off), exactly like a visitor. No logins, no guessing.
# ---------------------------------------------------------------------------

# Error pages that mean the name still points at a service that was shut down. Anyone
# could sign up to that service and put their own (scam) page on the company's address.
TAKEOVER_MARKERS = [
    "there isn't a github pages site here", "nosuchbucket", "the specified bucket does not exist",
    "no such app", "herokucdn.com/error-pages/no-such-app", "repository not found",
    "domain is not configured",
    "this shop is currently unavailable", "sorry, this shop is currently unavailable",
    "do you want to register", "help center closed", "project not found", "404 web site not found",
    "the feed has not been found", "fastly error: unknown domain", "is not a registered incontact",
    "whatever you were looking for doesn't currently exist at this address",
    "this uservoice subdomain is currently available", "unrecognized domain", "domain mapping upgrade",
]
ADMIN_PAGE_WORDS = ["admin", "dashboard", "control panel", "cpanel", "phpmyadmin", "jenkins", "grafana",
                    "kibana", "webmail", "sign in", "log in", "login", "remote desktop", "vpn"]


def check_subdomain_live(name: str, main_domain: str) -> dict:
    """Is this subdomain still running, and could a scammer use it?

    Returns Status (short words), Level (high/med/low/ok), Live (bool) and What's there.
    """
    out = {"Live": False, "Status": "", "What's there": "", "Level": "ok"}
    if not resolve(name):
        out.update(Status="Gone", **{"What's there": "The address no longer points anywhere."})
        return out
    try:
        r, html, scheme = _fetch_page(name, max_bytes=200_000)
    except requests.RequestException:
        out.update(Status="Not answering", **{"What's there": "The address exists but no web page answered."})
        return out
    page = _PageParser(html)
    low = (page.visible + " " + page.title + " " + html[:20_000]).lower()
    title = page.title.strip()[:80]
    final_host = clean_domain(r.url)

    if any(m in low for m in TAKEOVER_MARKERS):
        out.update(Live=True, Status="Could be taken over", Level="high",
                   **{"What's there": "Points at a service that was shut down. A scammer could sign up and put "
                                      "their own page on this address."})
        return out
    if r.status_code in (401, 403):
        out.update(Live=True, Status="Locked", Level="med",
                   **{"What's there": f"Running, but asks for a login or blocks visitors (error {r.status_code})."})
        return out
    if r.status_code >= 400:
        out.update(Status="Error page", **{"What's there": f"Only shows an error page (error {r.status_code})."})
        return out
    if final_host != name and (final_host == main_domain or final_host.endswith("." + main_domain)) \
            and rate_subdomain(final_host) == "ok":
        out.update(Live=True, Status="Goes to main site", Level="ok",
                   **{"What's there": f"Just sends visitors to {final_host}."})
        return out
    if any(m in low for m in PARKED_MARKERS + PLACEHOLDER_MARKERS) and not page.password_fields:
        out.update(Live=True, Status="Empty page", Level="low",
                   **{"What's there": "Running, but only a placeholder or default page." +
                                      (f" Title: {title}" if title else "")})
        return out
    if page.password_fields or any(w in (title + " " + name).lower() for w in ADMIN_PAGE_WORDS):
        what = "Live login page" if page.password_fields else "Live admin-style page"
        out.update(Live=True, Status=what, Level="high",
                   **{"What's there": "Anyone on the internet can reach this login. Scammers try passwords on "
                                      "pages like this, or copy them for fake look-alike pages." +
                                      (f" Title: {title}" if title else "")})
        return out
    if rate_subdomain(name) == "med":
        out.update(Live=True, Status="Live test site", Level="med",
                   **{"What's there": "A test or old site that's still running. These are often forgotten "
                                      "and not kept up to date." + (f" Title: {title}" if title else "")})
        return out
    out.update(Live=True, Status="Live", Level="low",
               **{"What's there": (f"Title: {title}" if title else "A normal web page.")
                  + ("" if scheme == "https" else " No HTTPS padlock.")})
    return out


def check_subdomains_live(names: list[str], main_domain: str) -> list[dict]:
    with ThreadPoolExecutor(max_workers=10) as pool:
        return list(pool.map(lambda n: check_subdomain_live(n, main_domain), names))


# ---------------------------------------------------------------------------
# Back-Door Finder: a polite "I found something" note for the company's security team.
# The app never sends it; the user copies it and sends it themselves.
# ---------------------------------------------------------------------------

def security_contacts(domain: str) -> list[str]:
    """Contacts from the company's public security.txt file (the official place to report problems)."""
    for url in (f"https://{domain}/.well-known/security.txt", f"https://{domain}/security.txt"):
        try:
            r = _session().get(url, timeout=8)
        except requests.RequestException:
            continue
        if r.ok and "contact:" in r.text.lower():
            return [ln.split(":", 1)[1].strip() for ln in r.text.splitlines()
                    if ln.lower().startswith("contact:")][:3]
    return []


def disclosure_note(company: str, items: list[dict]) -> str:
    """items: dicts with Subdomain, Status and What's there."""
    lines = []
    for x in items:
        lines.append(f"- {x['Subdomain']}: {x['Status']}. {x["What's there"]}")
    takeover = any(x["Status"] == "Could be taken over" for x in items)
    return (
        f"Subject: Security report for {company} - {len(items)} subdomain(s) worth checking\n\n"
        f"Hello {company} security team,\n\n"
        f"I was checking public certificate records with a free tool called EZIntel on {datetime.now():%d %B %Y} "
        f"and noticed the following. I only looked at them the way any visitor would. I did not try to log in, "
        f"change anything or use them.\n\n"
        + "\n".join(lines) + "\n\n"
        + ("The 'could be taken over' ones point to a service that seems to have been shut down. If someone else "
           "signed up to that service, they might be able to show their own page on your address. Removing the "
           "old DNS record usually fixes it.\n\n" if takeover else "")
        + "If these are already known or expected, sorry for the bother. I'm happy to answer any questions.\n\n"
        "Thanks,\n[Your name]\n"
    )
