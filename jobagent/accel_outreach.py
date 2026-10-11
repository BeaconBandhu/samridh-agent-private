"""Companies from startup-accelerator portfolios (Seedcamp, Techstars, Antler, Founders Factory, Entrepreneur First, 500 Global): an open application to
the founders of the AI-focused ones.

For each company: read its homepage (is it AI-focused?), find its founders from its own site (team / about pages), find a mailbox for each with
the free verifier (emailverify), send your outreach template with your resume. Run: python -m jobagent accel-outreach
"""
import json
import logging
import re
import time
from datetime import datetime, timedelta
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from . import db, emailverify, outreach, yc_outreach
from .config import DATA, env
from .filters import AI_TERMS
from .resolve import _registrable

log = logging.getLogger("agent")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36", "Accept-Language": "en"}
ACCELS = {
    "seedcamp": "https://seedcamp.com/companies/",
    "techstars": "https://www.techstars.com/portfolio",
    "antler": "https://www.antler.co/portfolio",
    "founders-factory": "https://foundersfactory.com/portfolio/",
}
SKIP_HOST = re.compile(r"linkedin|twitter|x\.com|facebook|instagram|youtube|google|apple|medium|github|crunchbase|notion|typeform|calendly|substack|wikipedia|"
                       r"cookie|privacy|hubspot|wordpress|cloudflare|eventbrite|spotify|vimeo|tiktok|forms\.|mailto|bit\.ly|t\.co|apps\.apple|play\.google", re.I)
CACHE = DATA / "accel"


def portfolio(accel: str, url: str) -> list[dict]:
    """[{'accel', 'name', 'domain'}] from one portfolio page; cached for a week."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{accel}.json"
    if f.exists() and datetime.fromtimestamp(f.stat().st_mtime) > datetime.now() - timedelta(days=7):
        return json.loads(f.read_text(encoding="utf-8"))
    try:
        soup = BeautifulSoup(httpx.get(url, headers=UA, timeout=40, follow_redirects=True).text, "html.parser")
    except Exception:
        return []
    own = urlparse(url).netloc.lower().removeprefix("www.")
    seen, out = set(), []
    for a in soup.select("a[href^=http]"):
        host = urlparse(a["href"]).netloc.lower().removeprefix("www.")
        if not host or own.split(".")[0] in host or SKIP_HOST.search(host):
            continue
        dom = _registrable(host)
        if dom in seen:
            continue
        seen.add(dom)
        img = a.find("img")
        name = (a.get("title") or a.get_text(" ", strip=True) or (img.get("alt") if img else "") or dom.split(".")[0]).strip()
        name = re.sub(r"^(link to|visit|go to|read more about)\s+", "", re.sub(r"\s+", " ", name), flags=re.I).strip()
        name = re.sub(r"(?i)[’']s (website|site|homepage)$|\s+(website|homepage)$", "", name).strip()
        name = name[:60] if 2 <= len(name) <= 60 else dom.split(".")[0].title()
        out.append({"accel": accel, "name": name, "domain": dom})
    f.write_text(json.dumps(out), encoding="utf-8")
    return out


def all_companies() -> list[dict]:
    out, seen = [], set()
    for accel, url in ACCELS.items():
        for c in portfolio(accel, url):
            if c["domain"] not in seen:
                seen.add(c["domain"])
                out.append(c)
    return out


def _homepage(domain: str) -> str:
    for u in (f"https://{domain}", f"https://www.{domain}"):
        try:
            r = httpx.get(u, headers=UA, timeout=20, follow_redirects=True)
            if r.status_code == 200:
                s = BeautifulSoup(r.text, "html.parser")
                return re.sub(r"\s+", " ", (s.title.get_text() if s.title else "") + " " + s.get_text(" ", strip=True))[:3500]
        except Exception:
            continue
    return ""


def run(limit: int = 5) -> dict:
    c = db.conn()
    out = {"looked_at": 0, "not_ai": 0, "no_founder": 0, "emails_sent": 0, "no_address": 0}
    done = {r[0] for r in c.execute("SELECT id FROM jobs WHERE id LIKE 'accel:%'")}
    for comp in all_companies():
        if out["looked_at"] >= limit:
            break
        jid = "accel:" + comp["domain"]
        if jid in done:
            continue
        out["looked_at"] += 1
        text = _homepage(comp["domain"])
        job = {"id": jid, "source": "accel", "title": "AI Engineer (open application)", "company": comp["name"], "location": "see company",
               "url": "https://" + comp["domain"], "description": f"{text} [{comp['accel']} portfolio company]", "posted_at": None, "applicants": None}
        db.upsert(c, job)
        if len(AI_TERMS.findall(text)) < 3:
            out["not_ai"] += 1
            c.execute("UPDATE jobs SET status='skipped', reason='accelerator company is not AI-focused' WHERE id=?", (jid,))
            c.commit()
            continue
        contacts = [x for x in outreach.find_contacts(comp["name"], comp["name"], comp["domain"], {**job, "notes": ""}, c) if x.get("first_name")][:2]
        sent = []
        for ct in contacts:
            first, last = outreach._split(ct.get("name") or ct["first_name"])
            email, how = ct.get("email"), "found"
            if not email:
                addr, v = emailverify.find(first, last, comp["domain"])
                if v == "verified":
                    email, how = addr, "verified"
                elif v == "unverifiable" and addr and ct is contacts[0] and yc_outreach._guess_allowed(c):
                    email, how = addr, "guess"
            if not email:
                continue
            email = email.lower()
            if c.execute("SELECT 1 FROM outreach WHERE email=?", (email,)).fetchone():
                continue
            subject, body = outreach.compose(first, comp["name"], outreach.DEFAULT_FOCUS)
            c.execute("INSERT OR IGNORE INTO outreach(company, display_company, domain, job_id, name, first_name, title, email, source, confidence, status, subject, body, notes) "
                      "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (comp["name"], comp["name"], comp["domain"], jid, ct.get("name") or first, first, ct.get("title") or "Founder", email, "accel-founder", "high", "drafted",
                       subject, body, f"{comp['accel']} portfolio ({how})"))
            c.commit()
            oid = c.execute("SELECT id FROM outreach WHERE email=?", (email,)).fetchone()["id"]
            ok, why = outreach.send_row(c, oid)
            if ok:
                sent.append(f"{ct.get('name') or first} <{email}>")
            elif "cap" in why:
                break
        if sent:
            out["emails_sent"] += len(sent)
            c.execute("UPDATE jobs SET status='applied', applied_at=datetime('now'), notes=? WHERE id=?", (f"open application: emailed {comp['accel']} founder(s): " + "; ".join(sent), jid))
        else:
            out["no_founder" if not contacts else "no_address"] += 1
            c.execute("UPDATE jobs SET status='needs_input', notes=? WHERE id=?", (f"{comp['accel']} company, AI-focused; " + ("no founders found on its site" if not contacts else "no verifiable address"), jid))
        c.commit()
        time.sleep(1)
    log.info("accelerator outreach: %s", out)
    return out
