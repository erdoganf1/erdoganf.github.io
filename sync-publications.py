#!/usr/bin/env python3
"""Sync verified public scholarly metadata, preserving manually curated records."""
import argparse
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORCID = "0000-0002-2489-2379"
CACHE = ROOT / "publications-auto.json"
PAGE = ROOT / "publications.html"
START, END = "<!-- PUBLICATIONS:START -->", "<!-- PUBLICATIONS:END -->"
CATEGORIES = {"journal-article": "journal", "proceedings-article": "conference",
              "conference-paper": "conference", "dissertation": "thesis", "dissertation-thesis": "thesis"}
ARTICLE = re.compile(r'<article class="publication"[\s\S]*?</article>')
YEAR = re.compile(r'<span class="pub-year">(\d{4})</span>')
TITLE = re.compile(r'<h3>([\s\S]*?)</h3>')
DOI = re.compile(r'https://doi\.org/([^"\s<>]+)', re.I)
TAGS = re.compile(r'<[^>]+>')

def clean(value):
    return " ".join(html.unescape(TAGS.sub("", str(value or ""))).split())

def norm(value):
    return "".join(c for c in unicodedata.normalize("NFKD", clean(value)).casefold()
                   if c.isalnum() and not unicodedata.combining(c))

def doi_id(value):
    value = urllib.parse.unquote(str(value or "")).strip()
    value = re.sub(r"^(https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value, flags=re.I)
    return value.lower() if re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", value, re.I) else ""

def request_json(url, allow_404=False):
    req = urllib.request.Request(url, headers={"Accept":"application/json",
        "User-Agent":"FurkanErdoganPublications/1.0 (+https://erdoganf.org/publications.html)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if allow_404 and exc.code == 404:
                return None
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))

def first(values):
    return clean(values[0]) if isinstance(values, list) and values else ""

def year_from_crossref(work):
    for key in ("published", "published-print", "published-online", "issued"):
        try:
            y = int(work[key]["date-parts"][0][0])
            if 1900 <= y <= 2100:
                return y
        except (KeyError, IndexError, TypeError, ValueError):
            pass
    return None

def name(author):
    return clean(" ".join([str(author.get("given") or ""), str(author.get("family") or "")]).strip()
                 or author.get("name") or "")

def is_owner(author):
    if str(author.get("ORCID", "")).rstrip("/").split("/")[-1] == ORCID:
        return True
    return norm(author.get("family")) == "erdogan" and norm(author.get("given")) in ("furkan", "f", "furkanf")

def crossref_record(work, orcid_confirmed=False):
    doi, title = doi_id(work.get("DOI")), first(work.get("title"))
    category, year = CATEGORIES.get(work.get("type")), year_from_crossref(work)
    authors = work.get("author") or []
    # Never rely on names alone: Crossref search needs exact ORCID; ORCID DOI
    # lookup also requires a corresponding name or ORCID in publisher metadata.
    exact = any(str(a.get("ORCID", "")).rstrip("/").split("/")[-1] == ORCID for a in authors)
    if not (doi and title and category and year and (exact or (orcid_confirmed and any(is_owner(a) for a in authors)))):
        return None
    venue = first(work.get("container-title")) or clean(work.get("publisher"))
    if not venue:
        venue = {"journal":"Journal article","conference":"Conference paper","thesis":"Dissertation or thesis"}[category]
    return {"doi":doi, "title":title, "year":year, "category":category, "venue":venue,
            "authors":[{"name":name(a), "self":is_owner(a)} for a in authors if name(a)]}

def crossref_search():
    # Filter by the exact ORCID identifier provided by the publisher.
    cursor = "*"
    seen = set()
    for _ in range(20):
        args = urllib.parse.urlencode({"filter":"orcid:"+ORCID, "rows":100, "cursor":cursor})
        message = request_json("https://api.crossref.org/works?" + args)["message"]
        items = message.get("items", [])
        if not items:
            break
        for item in items:
            record = crossref_record(item)
            if record and record["doi"] not in seen:
                seen.add(record["doi"])
                yield record
        cursor = message.get("next-cursor")
        if not cursor or len(items) < 100:
            break
        time.sleep(.2)

def orcid_dois():
    # Read public work summaries only, and use DOI self identifiers.
    data = request_json("https://pub.orcid.org/v3.0/" + ORCID + "/works")
    if "group" not in data:
        raise ValueError("ORCID works response missing group")
    for group in data.get("group") or []:
        for work in group.get("work-summary", []):
            if work.get("type") not in CATEGORIES:
                continue
            for identifier in (work.get("external-ids") or {}).get("external-id", []):
                if identifier.get("external-id-type", "").lower() == "doi" and identifier.get("external-id-relationship") == "self":
                    value = doi_id(identifier.get("external-id-value"))
                    if value:
                        yield value

def article_key(article):
    match = TITLE.search(article)
    doi_match = DOI.search(article)
    return (norm(match.group(1)) if match else "", doi_id(html.unescape(doi_match.group(1))) if doi_match else "")

def render(record):
    escape = lambda v: html.escape(str(v), quote=True)
    href = "https://doi.org/" + urllib.parse.quote(record["doi"], safe="/:()-._~")
    author_html = ", ".join(("<strong>"+escape(a["name"])+"</strong>") if a["self"] else escape(a["name"]) for a in record["authors"])
    link = '<a href="'+escape(href)+'" target="_blank" rel="noopener noreferrer">'
    return ('<article class="publication" data-category="'+escape(record["category"])+'"><span class="pub-year">'+
        escape(record["year"])+'</span><div><p class="pub-type">'+escape(record["venue"])+'</p><h3>'+
        link+escape(record["title"])+'</a></h3><p>'+author_html+'</p></div><a class="pub-link" href="'+
        escape(href)+'" target="_blank" rel="noopener noreferrer">View DOI</a></article>')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Rebuild from curated entries and last good cache.")
    args = parser.parse_args()
    index = (ROOT/"index.html").read_text(encoding="utf-8")
    section = index.split('<section id="publications"',1)[1].split("</section>",1)[0]
    curated = ARTICLE.findall(section)
    # Never replace an unexpectedly empty curated publication section.
    if not curated:
        raise RuntimeError("No curated publications found; refusing to rewrite.")
    existing = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else []
    records = {row["doi"]:row for row in existing}
    added_sources = 0
    if not args.offline:
        # Do not discard cached metadata if either external provider is down.
        try:
            crossref = list(crossref_search())
            for record in crossref:
                records[record["doi"]] = record
            print(f"Crossref: {len(crossref)} verified DOI records.")
            added_sources += 1
        except Exception as exc:
            print(f"::warning::Crossref search failed; retaining cache: {exc}")
        try:
            dois = sorted(set(orcid_dois()))
            print(f"ORCID: {len(dois)} public work DOIs.")
            added_sources += 1
            for doi in dois:
                if doi in records:
                    continue
                try:
                    result = request_json("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe=""), allow_404=True)
                    if result:
                        rec = crossref_record(result["message"], orcid_confirmed=True)
                        if rec:
                            records[doi] = rec
                except Exception as exc:
                    print(f"::warning::DOI lookup failed for {doi}; retained existing data: {exc}")
                time.sleep(.2)
        except Exception as exc:
            print(f"::warning::ORCID lookup failed; retaining cache: {exc}")
        if added_sources == 0:
            print("::warning::Both feeds unavailable; publishing last known good records.")
    titles, dois = set(), set()
    output = []
    for article in curated:
        title, doi = article_key(article)
        titles.add(title)
        if doi:
            dois.add(doi)
        output.append((int(YEAR.search(article).group(1)), article))
    for row in sorted(records.values(), key=lambda r: (-r["year"], r["title"].casefold(), r["doi"])):
        title = norm(row["title"])
        if row["doi"] in dois or title in titles:
            continue
        titles.add(title)
        dois.add(row["doi"])
        output.append((row["year"], render(row)))
    output.sort(key=lambda x: -x[0])
    page = PAGE.read_text(encoding="utf-8")
    if page.count(START) != 1 or page.count(END) != 1:
        raise RuntimeError("Publication page markers missing or duplicated.")
    prefix, rest = page.split(START,1)
    _, suffix = rest.split(END,1)
    updated = prefix+START+"\n"+ "\n".join("        "+card for _,card in output)+"\n        "+END+suffix
    if updated != page:
        PAGE.write_text(updated, encoding="utf-8")
    CACHE.parent.mkdir(exist_ok=True)
    serialized = json.dumps(sorted(records.values(), key=lambda r:r["doi"]), ensure_ascii=False, indent=2)+"\n"
    if not CACHE.exists() or CACHE.read_text(encoding="utf-8") != serialized:
        CACHE.write_text(serialized, encoding="utf-8")
    print(f"Preserved {len(curated)} curated records; {len(output)-len(curated)} additional records displayed.")
    if not args.offline and added_sources == 0:
        print("External synchronization not confirmed; fallback content remains available.")

if __name__ == "__main__":
    main()
