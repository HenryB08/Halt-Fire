#!/usr/bin/env python3
"""HALT Fire website health check.

Static checks (default, no network):
  - every internal href/src resolves to a file in the repo
  - every same-page / cross-page #anchor exists
  - no hot-linked legacy hosts (gogreenfire.com uploads, mcusercontent, webflow)
  - JSON-LD blocks parse; no price/rating fields slipped in unreviewed
  - each indexable page has title, meta description, canonical, one <h1>
  - no duplicate element ids
  - CSP meta present on every page
  - sitemap.xml URLs map to files and robots.txt points at the sitemap
  - no obvious secrets (API keys, tokens, private keys) in tracked text files

  --live   also fetch every sitemap URL and local asset from https://haltfire.com
           and report any non-200 response.

Exit code is non-zero when any check fails. Python 3.9+ standard library only.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://haltfire.com"
SKIP_PAGES = {"google762d746062ae3277.html"}
REDIRECT_STUBS = {"shop.html"}
NOINDEX_OK = {"404.html"}
LEGACY_HOSTS = ("gogreenfire.com/wp-content", "mcusercontent.com", "website-files.com", "webflow.com")
SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "AWS access key"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"\bshp(at|ss|ca|pa)_[0-9a-fA-F]{32}\b", "Shopify admin token"),
    (r"\bsk_live_[0-9a-zA-Z]{20,}", "Stripe secret key"),
    (r"\bgh[pousr]_[0-9A-Za-z]{36}\b", "GitHub token"),
    (r"\bxox[baprs]-[0-9A-Za-z-]{10,}", "Slack token"),
    (r"AIza[0-9A-Za-z_\-]{35}", "Google API key"),
]
# Structured-data fields that must only be added with verified, current data.
GUARDED_SCHEMA_KEYS = ("aggregateRating", "review", "offers", "price")


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.refs, self.h1 = [], [], 0
        self.title = self.desc = self.canonical = self.csp = self.robots = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if "name" in a and tag == "a":
            self.ids.append(a["name"])
        for k in ("href", "src", "data-bg", "poster", "action"):
            if a.get(k):
                self.refs.append((tag, k, a[k]))
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                self.refs.append((tag, "srcset", part.strip().split(" ")[0]))
        if tag == "h1":
            self.h1 += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            n = (a.get("name") or "").lower()
            if n == "description":
                self.desc = a.get("content")
            if n == "robots":
                self.robots = a.get("content")
            if (a.get("http-equiv") or "").lower() == "content-security-policy":
                self.csp = a.get("content")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data


def html_pages():
    return sorted(f for f in os.listdir(ROOT) if f.endswith(".html") and f not in SKIP_PAGES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="also check production URLs")
    args = ap.parse_args()
    errors, warnings = [], []
    parsed = {}

    for page in html_pages():
        src = open(os.path.join(ROOT, page), encoding="utf-8").read()
        p = PageParser()
        p.feed(src)
        parsed[page] = (p, src)

    local_assets = set()
    for page, (p, src) in parsed.items():
        # duplicate ids
        seen = set()
        for i in p.ids:
            if i in seen:
                errors.append(f"{page}: duplicate id '{i}'")
            seen.add(i)
        # references
        for tag, attr, ref in p.refs:
            if any(h in ref for h in LEGACY_HOSTS):
                errors.append(f"{page}: hot-linked legacy asset {ref}")
            if re.match(r"^(https?:|mailto:|tel:|javascript:|data:|#$)", ref):
                continue
            url = urllib.parse.urlparse(ref)
            path = urllib.parse.unquote(url.path)
            if path:
                target = os.path.normpath(os.path.join(ROOT, path.lstrip("/")))
                if path.endswith("/"):
                    target = os.path.join(target, "index.html")
                if not os.path.exists(target):
                    errors.append(f"{page}: missing local file '{ref}' ({tag} {attr})")
                    continue
                local_assets.add(os.path.relpath(target, ROOT))
            if url.fragment and tag == "a":
                tpage = os.path.basename(path) if path else page
                if tpage in parsed and url.fragment not in parsed[tpage][0].ids:
                    errors.append(f"{page}: broken anchor '{ref}'")
        # assets referenced from CSS url(), JS string literals and absolute haltfire.com URLs
        for ref in set(re.findall(r"url\(\s*['\"]?([^'\")]+)", src)) | set(re.findall(r"['\"]((?:img|docs|fonts)/[^'\"\s>]+)['\"]", src)) \
                | set(m.replace(SITE + "/", "") for m in re.findall(re.escape(SITE) + r"/(?:img|docs|fonts)/[^'\"\s<>)]+", src)):
            if ref.startswith(("http", "data:", "#")):
                if any(h in ref for h in LEGACY_HOSTS):
                    errors.append(f"{page}: hot-linked legacy asset {ref}")
                continue
            path = urllib.parse.unquote(urllib.parse.urlparse(ref).path).lstrip("/")
            if path and not os.path.exists(os.path.join(ROOT, path)):
                errors.append(f"{page}: missing local file '{ref}' (CSS/JS/absolute URL)")
            elif path:
                local_assets.add(os.path.normpath(path))
        # metadata
        if page in REDIRECT_STUBS:
            continue
        if not p.csp:
            errors.append(f"{page}: missing Content-Security-Policy meta")
        if page in NOINDEX_OK:
            continue
        if p.robots and "noindex" in p.robots:
            continue  # intentionally not indexed (legal pages); search metadata optional
        if not (p.title or "").strip():
            errors.append(f"{page}: missing <title>")
        elif len(p.title.strip()) > 70:
            warnings.append(f"{page}: title {len(p.title.strip())} chars (may truncate in results)")
        if not p.desc:
            errors.append(f"{page}: missing meta description")
        if not p.canonical:
            errors.append(f"{page}: missing canonical")
        elif p.canonical.rstrip("/") not in (f"{SITE}/{page}", SITE) and not (page == "index.html" and p.canonical.rstrip("/") == SITE):
            warnings.append(f"{page}: canonical points to {p.canonical}")
        if p.h1 != 1:
            errors.append(f"{page}: {p.h1} <h1> elements (expected 1)")
        # JSON-LD
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', src, re.S):
            try:
                data = json.loads(m.group(1))
            except ValueError as e:
                errors.append(f"{page}: invalid JSON-LD ({e})")
                continue
            blob = json.dumps(data)
            for k in GUARDED_SCHEMA_KEYS:
                if f'"{k}"' in blob:
                    warnings.append(f"{page}: JSON-LD contains '{k}' - confirm it is verified and visible on the page")

    # sitemap / robots
    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    for loc in locs:
        path = urllib.parse.urlparse(loc).path.lstrip("/") or "index.html"
        if not os.path.exists(os.path.join(ROOT, path)):
            errors.append(f"sitemap.xml: {loc} has no file")
    robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
    if f"Sitemap: {SITE}/sitemap.xml" not in robots:
        errors.append("robots.txt: sitemap reference missing")

    # secrets
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "img", "fonts", "docs")]
        for fn in filenames:
            if not fn.endswith((".html", ".js", ".json", ".txt", ".md", ".yml", ".yaml", ".py", ".xml", ".css")):
                continue
            text = open(os.path.join(dirpath, fn), encoding="utf-8", errors="ignore").read()
            for pat, label in SECRET_PATTERNS:
                if re.search(pat, text):
                    errors.append(f"{os.path.relpath(os.path.join(dirpath, fn), ROOT)}: possible {label}")

    if args.live:
        urls = locs + [f"{SITE}/{a}" for a in sorted(local_assets)]
        for u in urls:
            try:
                req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "haltfire-health-check"})
                code = urllib.request.urlopen(req, timeout=30).status
            except urllib.error.HTTPError as e:
                code = e.code
            except Exception as e:  # network failure
                code = f"error: {e}"
            if code != 200:
                errors.append(f"live: {u} -> {code}")
        print(f"live: checked {len(urls)} URLs")

    print(f"pages: {len(parsed)}  local assets referenced: {len(local_assets)}  sitemap URLs: {len(locs)}")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print("RESULT:", "FAIL" if errors else "PASS", f"({len(errors)} errors, {len(warnings)} warnings)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
