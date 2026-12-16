"""Sketchy Checker extras for Personal mode: scam texts, QR codes and fake online shops.

Nothing typed, pasted or uploaded here is saved: texts and pictures are checked in
memory and then forgotten. Website checks are the same passive look-ups as elsewhere.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

from ezintel import checks

# ---------------------------------------------------------------------------
# 1. Scam text / email checker
# ---------------------------------------------------------------------------

URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"')]+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|au|info|xyz|"
                    r"top|click|link|live|shop|site|online|app|io|co|me|ly|gl|cc|ru|cn|tk)(?:/[^\s<>\"')]*)?",
                    re.I)
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "rebrand.ly", "cutt.ly",
              "shorturl.at", "rb.gy", "t.ly", "tiny.cc"}
BRANDS = {"auspost": "auspost.com.au", "australia post": "auspost.com.au", "mygov": "my.gov.au",
          "ato": "ato.gov.au", "linkt": "linkt.com.au", "commbank": "commbank.com.au", "netflix": "netflix.com",
          "paypal": "paypal.com", "apple": "apple.com", "microsoft": "microsoft.com", "amazon": "amazon.com.au",
          "telstra": "telstra.com.au", "optus": "optus.com.au", "roblox": "roblox.com", "discord": "discord.com",
          "steam": "steampowered.com", "epic games": "epicgames.com", "fortnite": "epicgames.com",
          "medicare": "servicesaustralia.gov.au", "centrelink": "servicesaustralia.gov.au", "dhl": "dhl.com",
          "westpac": "westpac.com.au", "nab": "nab.com.au", "anz": "anz.com.au"}

# (pattern, level, why) - simple signs scammers use again and again.
TEXT_SIGNS = [
    (r"\b(urgent|immediately|within 24 hours|final notice|last chance|act now|expires? today|suspended|"
     r"locked|deactivated)\b", "med", "It rushes you. Scammers want you to panic and click before you think."),
    (r"\b(won|winner|prize|lottery|congratulations|selected|reward|free gift|giveaway|claim)\b", "med",
     "It says you've won something. Real prizes don't arrive out of nowhere."),
    (r"\b(gift ?cards?|itunes card|google play card|steam card|bitcoin|crypto|wire transfer|western union)\b",
     "high", "It mentions gift cards or crypto. Real companies never ask you to pay that way."),
    (r"\b(password|pin|one[- ]time code|verification code|security code|login details|bank details|card number)\b",
     "high", "It asks about passwords, codes or bank details. Never share those."),
    (r"\b(parcel|package|delivery|redeliver|customs fee|unpaid toll|toll notice|small fee|\$\d+(\.\d\d)? fee)\b",
     "med", "It's about a parcel, toll or small fee. That's the most common scam text in Australia."),
    (r"\b(free robux|free v-?bucks|free nitro|free skins|double your)\b", "high",
     "It promises free game money or skins. These are always scams."),
    (r"\b(refund|overpaid|tax return|rebate)\b", "low", "It offers you money back. Check by logging in yourself, "
                                                        "not through the link."),
    (r"\b(dear customer|dear user|valued customer)\b", "low",
     "It doesn't use your name. Real companies usually do."),
    (r"\b(hi mum|hi dad|new number|lost my phone)\b", "high",
     "\"Hi Mum, I've got a new number\" is a well-known scam. Call your family on their old number first."),
]


@dataclass
class TextResult:
    level: str = "ok"
    verdict: str = ""
    reasons: list[tuple[str, str]] = field(default_factory=list)  # (level, why)
    links: list[str] = field(default_factory=list)


RANK = {"ok": 0, "low": 1, "med": 2, "high": 3}


def _domain_of(link: str) -> str:
    return checks.clean_domain(link if "://" in link else "https://" + link)


def check_text(text: str) -> TextResult:
    """Look for scam signs in a text message or email. The text isn't stored anywhere."""
    out = TextResult()
    low = text.lower()
    for pattern, level, why in TEXT_SIGNS:
        if re.search(pattern, low):
            out.reasons.append((level, why))

    links = list(dict.fromkeys(m.group(0).rstrip(".,!?") for m in URL_RE.finditer(text)))
    out.links = links
    for link in links:
        d = _domain_of(link)
        if d in SHORTENERS:
            out.reasons.append(("med", f"The link `{d}` is a shortened link, so you can't see where it really goes."))
        if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", d):
            out.reasons.append(("high", f"The link is just numbers ({d}), not a proper website name."))
        if any(w in d for w in checks.GAMER_BAIT_WORDS):
            out.reasons.append(("med", f"The link `{d}` uses scam bait words like free, gift or claim."))
        for brand, real in BRANDS.items():
            if re.search(r"\b" + re.escape(brand) + r"\b", low) and \
                    checks._registrable(d) != checks._registrable(real):
                out.reasons.append(("high", f"It talks about {brand.title() if len(brand) > 3 else brand.upper()}, "
                                            f"but the link goes to `{d}`, not the real {real}."))
                break
    if links and not any(r[0] in ("med", "high") for r in out.reasons):
        out.reasons.append(("low", "It has a link. When in doubt, don't tap links in messages: open the app or "
                                   "type the website yourself."))

    # One reason per sentence is enough.
    seen, uniq = set(), []
    for r in out.reasons:
        if r[1] not in seen:
            seen.add(r[1])
            uniq.append(r)
    out.reasons = sorted(uniq, key=lambda r: -RANK[r[0]])
    highs = sum(r[0] == "high" for r in out.reasons)
    meds = sum(r[0] == "med" for r in out.reasons)
    if highs or meds >= 2:
        out.level, out.verdict = "high", "This looks like a scam"
    elif meds:
        out.level, out.verdict = "med", "Be careful: this has some scam signs"
    elif out.reasons:
        out.level, out.verdict = "low", "Probably fine, but stay careful"
    else:
        out.level, out.verdict = "ok", "No scam signs found"
    return out


# ---------------------------------------------------------------------------
# 2. QR code checker
# ---------------------------------------------------------------------------

def read_qr(image_bytes: bytes) -> list[str]:
    """What the QR code(s) in a picture say. The picture isn't stored anywhere."""
    from PIL import Image
    import zxingcpp

    img = Image.open(io.BytesIO(image_bytes))
    img.thumbnail((1600, 1600))
    return [r.text for r in zxingcpp.read_barcodes(img) if r.text]


def qr_kind(text: str) -> str:
    t = text.strip().lower()
    if t.startswith(("http://", "https://", "www.")):
        return "link"
    if t.startswith("wifi:"):
        return "wifi"
    if t.startswith(("mailto:", "smsto:", "sms:", "tel:")):
        return "message"
    if t.startswith(("bitcoin:", "ethereum:")) or re.match(r"^(bc1|[13])[a-z0-9]{25,}$", t):
        return "crypto"
    if URL_RE.fullmatch(text.strip()):
        return "link"
    return "text"


# ---------------------------------------------------------------------------
# 3. Fake online shop checker
# ---------------------------------------------------------------------------

DEAL_RE = re.compile(r"\b([5-9]\d)\s?% off\b|\bclearance sale\b|\bclosing down\b|\blimited time\b", re.I)
CONTACT_SIGNS = {
    "ABN": re.compile(r"\babn\b[:\s]*\d{2}\s?\d{3}\s?\d{3}\s?\d{3}", re.I),
    "phone number": re.compile(r"(\+61|\b0)[2-478](?:[ -]?\d){8}\b|\b1[38]00[ -]?\d{3}[ -]?\d{3}\b"),
    "street address": re.compile(r"\b\d{1,5}\s+[A-Z][a-z]+\s+(St|Street|Rd|Road|Ave|Avenue|Dr|Drive|Pde|Hwy)\b"),
    "returns or refund policy": re.compile(r"\b(returns? policy|refund policy|returns? & refunds?)\b", re.I),
}
SAFE_PAY = re.compile(r"\b(paypal|afterpay|zip pay|apple pay|google pay|visa|mastercard)\b", re.I)
RISKY_PAY = re.compile(r"\b(bank transfer only|direct deposit only|bitcoin|crypto|gift card)\b", re.I)


def check_shop(raw: str) -> dict:
    """One visit to the shop's home page plus an age look-up. Returns level, verdict and reasons."""
    domain = checks.clean_domain(raw)
    out = {"domain": domain, "level": "ok", "verdict": "", "reasons": [], "age": None, "title": "", "found": []}
    if not domain or not checks.resolve(domain):
        out.update(level="high", verdict="This shop's website doesn't exist",
                   reasons=[("high", "The address doesn't go anywhere. Check the spelling.")])
        return out
    reasons = out["reasons"]
    age = checks.domain_age_days(domain)
    out["age"] = age
    if age is None:
        reasons.append(("med", "We couldn't find out how old this website is."))
    elif age < 90:
        reasons.append(("high", f"The website is brand new ({age} days old). Fake shops are usually only weeks old."))
    elif age < 365:
        reasons.append(("med", f"The website is less than a year old ({age} days)."))
    else:
        reasons.append(("ok", f"The website has been around for {age // 365} year(s)."))

    try:
        r, html, scheme = checks._fetch_page(domain)
    except Exception:
        reasons.append(("high", "The shop's page didn't load."))
        html, scheme = "", "http"
    page = checks._PageParser(html) if html else None
    text = (page.visible + " " + page.title) if page else ""
    out["title"] = page.title.strip()[:80] if page else ""
    if scheme != "https":
        reasons.append(("high", "No padlock (HTTPS). Never type card details on a shop without one."))
    found = [name for name, rx in CONTACT_SIGNS.items() if rx.search(text)]
    out["found"] = found
    missing = [n for n in CONTACT_SIGNS if n not in found]
    if found:
        reasons.append(("ok", "Shows: " + ", ".join(found) + "."))
    if len(missing) >= 3:
        reasons.append(("med", "The home page doesn't show: " + ", ".join(missing) + ". Real shops make it easy "
                                                                                    "to contact them."))
    if DEAL_RE.search(text):
        reasons.append(("med", "Huge discounts like 70-90% off. If it seems too good to be true, it usually is."))
    if RISKY_PAY.search(text):
        reasons.append(("high", "Asks for bank transfer, crypto or gift cards. Real shops let you pay by card or "
                                "PayPal, which can get your money back."))
    elif SAFE_PAY.search(text):
        reasons.append(("ok", "Offers payment options that can protect you (like PayPal or card)."))

    reasons.sort(key=lambda x: -RANK[x[0]])
    highs = sum(x[0] == "high" for x in reasons)
    meds = sum(x[0] == "med" for x in reasons)
    if highs:
        out.update(level="high", verdict="Be very careful: this could be a fake shop")
    elif meds >= 2:
        out.update(level="med", verdict="Some warning signs: check it carefully before you buy")
    elif meds:
        out.update(level="low", verdict="Mostly looks OK, with one thing to check")
    else:
        out.update(level="ok", verdict="Looks like a real shop")
    return out
