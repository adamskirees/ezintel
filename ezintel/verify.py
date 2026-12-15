"""'Prove it's your website': simple domain ownership checks.

Each website gets its own code. Whoever can put that code on the website (in its DNS,
as a small file, or as a tag on the home page) must be in charge of it. The code
doesn't need to be secret: only the website's owner can put it there.

All three checks are ordinary lookups any visitor could do.
"""

from __future__ import annotations

import hashlib
import re

from ezintel import checks

FILE_PATH = "/.well-known/ezintel-verify.txt"
META_NAME = "ezintel-verify"
TXT_PREFIX = "ezintel-verify="


def site(domain: str) -> str:
    """The website name without 'www.', so example.com and www.example.com share one code."""
    d = checks.clean_domain(domain)
    return d[4:] if d.startswith("www.") else d


def code_for(domain: str) -> str:
    d = site(domain)
    return "ez-" + hashlib.sha256(f"ezintel-verify:{d}".encode()).hexdigest()[:20]


def txt_record(domain: str) -> str:
    return TXT_PREFIX + code_for(domain)


def meta_tag(domain: str) -> str:
    return f'<meta name="{META_NAME}" content="{code_for(domain)}">'


def _dns(domain: str, code: str) -> bool:
    try:
        import dns.resolver
        for name in (domain, f"_ezintel.{domain}"):
            try:
                for rr in dns.resolver.resolve(name, "TXT", lifetime=8):
                    if code in b"".join(rr.strings).decode(errors="ignore"):
                        return True
            except Exception:
                continue
    except ImportError:
        pass
    return False


def _get(url: str) -> str:
    try:
        r = checks._session().get(url, timeout=10, allow_redirects=True)
        return r.text[:200_000] if r.ok else ""
    except Exception:
        return ""


def _file(domain: str, code: str) -> bool:
    for host in (domain, f"www.{domain}"):
        if code in _get(f"https://{host}{FILE_PATH}"):
            return True
    return False


def _meta(domain: str, code: str) -> bool:
    pat = re.compile(r"<meta[^>]+" + re.escape(META_NAME) + r"[^>]+>", re.I)
    for host in (domain, f"www.{domain}"):
        if any(code in tag for tag in pat.findall(_get(f"https://{host}/"))):
            return True
    return False


def check(domain: str) -> str | None:
    """Which way the code was found ('DNS record', 'file' or 'page tag'), or None if not found."""
    d = site(domain)
    if not d:
        return None
    code = code_for(d)
    if _dns(d, code):
        return "DNS record"
    if _file(d, code):
        return "file"
    if _meta(d, code):
        return "page tag"
    return None
