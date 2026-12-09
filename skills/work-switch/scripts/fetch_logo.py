"""Find a company's logo and save it into the project's logos/ folder.

Usage:
    python fetch_logo.py <project> "Company Name"            # Wikipedia's infobox logo (SVG when there is one)
    python fetch_logo.py <project> "Company Name" --url URL  # a logo URL the agent found (company site, press kit)
    python fetch_logo.py <project> "Company Name" --file F   # a file the user gave

Prints where it saved the file, its size and its main colours. Logos may be outdated on Wikipedia: compare with
the company's own site when you can. SVGs are checked for scripts and external references before they're kept.
"""
import argparse
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

UA = {"User-Agent": "work-switch/1.0 (a Claude Code skill; personal career-announcement videos)"}
API = "https://en.wikipedia.org/w/api.php"


def get(url, data=False):
    for wait in (0, 2, 5, 10):   # Wikipedia answers 429 when asked too fast
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read() if data else json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
    raise SystemExit("Wikipedia keeps rate-limiting: wait a minute and try again")


def file_url(title):
    q = urllib.parse.urlencode({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "url", "format": "json"})
    info = next(iter(get(f"{API}?{q}")["query"]["pages"].values()))
    return info["imageinfo"][0]["url"] if "imageinfo" in info else None


def wiki_logo(company):
    """The logo named in the article's infobox (`| logo = ...`), from the best-matching company article."""
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": f"{company} company", "format": "json",
                                "srlimit": 5})
    key = re.sub(r"[^a-z0-9]", "", company.lower())
    hits = get(f"{API}?{q}")["query"]["search"]
    hits.sort(key=lambda h: re.sub(r"[^a-z0-9]", "", h["title"].lower().split("(")[0]) != key)
    for hit in hits:
        q = urllib.parse.urlencode({"action": "parse", "page": hit["title"], "prop": "wikitext", "section": 0,
                                    "format": "json", "redirects": 1})
        text = get(f"{API}?{q}").get("parse", {}).get("wikitext", {}).get("*", "")
        m = re.search(r"\|\s*logo\s*=\s*(?:\[\[)?(?:File:|Image:)?\s*([^|\]\n}]+\.(?:svg|png|jpg|jpeg))", text, re.I)
        if m:
            url = file_url("File:" + m.group(1).strip())
            if url:
                return url, f"{hit['title']} infobox / {m.group(1).strip()}"
    return None, None


def safe_svg(text):
    bad = re.search(r"<script|<foreignObject|\son\w+\s*=|(?:href|src)\s*=\s*[\"'](?!#|data:image)[a-z]+:", text, re.I)
    if bad:
        raise SystemExit(f"refusing this SVG: it contains {bad.group(0)!r}")
    return text


def colours(text):
    fills = re.findall(r"(?:fill|stop-color)\s*[:=]\s*[\"']?\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b", text)
    norm = [("#" + "".join(c * 2 for c in f[1:]) if len(f) == 4 else f).upper() for f in fills]
    return [c for c, _ in Counter(norm).most_common(4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("company")
    ap.add_argument("--url")
    ap.add_argument("--file")
    a = ap.parse_args()
    out_dir = Path(a.project) / "logos"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", a.company.lower()).strip("-")
    if a.file:
        src, data, where = a.file, Path(a.file).read_bytes(), "user file"
    else:
        src, where = (a.url, "given URL") if a.url else wiki_logo(a.company)
        if not src:
            sys.exit(f"no logo found for {a.company!r}: find one on the company's site and pass --url, "
                     "or leave the logo out and the sign will spell the name in neon")
        data = get(src, data=True)
    ext = Path(urllib.parse.urlparse(src).path).suffix.lower() or ".png"
    if data.lstrip()[:5] in (b"<?xml", b"<svg ") or b"<svg" in data[:500]:
        ext = ".svg"
    out = out_dir / f"{slug}{ext}"
    if ext == ".svg":
        text = safe_svg(data.decode("utf-8", "replace"))
        out.write_text(text)
        print(json.dumps({"file": str(out), "source": where, "url": src, "colours": colours(text)}))
    else:
        if a.file:
            shutil.copyfile(a.file, out)
        else:
            out.write_bytes(data)
        print(json.dumps({"file": str(out), "source": where, "url": src}))


if __name__ == "__main__":
    main()
