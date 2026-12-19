#!/usr/bin/env python3
"""Refresh the citation counts shown on the Researcher page.

Asks Google Scholar for the profile page, picks out the papers listed in PAPERS and writes their "Cited by"
counts to a JSON file. The citation badges on the Researcher page read that file.

Usage: update_citations.py <citations.json>

An unsuccessful read exits nonzero and leaves the previous counts and dates intact.
If Scholar refuses a request, the next scheduled run can try again.
"""
import datetime
import gzip
import http.client
import json
import sys
import urllib.error
import urllib.request
import zlib
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

USER = "REtoPf8AAAAJ"
# JSON key -> the paper's id on the Scholar profile (what follows "citation_for_view=USER:" in its link).
PAPERS = {
    "amphion": "d1gkVwhDpl0C",
    "yue2": "YOwf2qJgpHMC",
    "foleycrafter": "qjMakFHDy7sC",
}
# The profile page lists up to 20 papers: the most cited ones, or the newest ones with "sortby=pubdate".
# Longer lists need "cstart" in the address, which Scholar's robots.txt does not allow.
MOST_CITED = f"https://scholar.google.com/citations?user={USER}&hl=en"
NEWEST = MOST_CITED + "&sortby=pubdate"
HEADERS = {
    "User-Agent": "citation-count-updater/1.0 (automated script; reads one public profile page a day)",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip",
}


class ScholarError(Exception):
    """A request failed or the response cannot supply reliable counts."""


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
    except urllib.error.HTTPError as error:
        raise ScholarError(f"HTTP {error.code}") from error
    except (OSError, EOFError, zlib.error, http.client.HTTPException) as error:
        raise ScholarError(str(error) or type(error).__name__) from error
    return body.decode("utf-8", "replace")


class PublicationRows(HTMLParser):
    """Pair each citation link with the paper in the same Scholar table row."""

    def __init__(self):
        super().__init__()
        self.counts = {}
        self.in_row = False
        self.paper = None
        self.count_text = None

    def handle_starttag(self, tag, attrs):
        if tag not in ("tr", "a"):
            return
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "tr":
            self.in_row = "gsc_a_tr" in classes
            self.paper = None
            self.count_text = None
        elif self.in_row:
            query = parse_qs(urlsplit(attrs.get("href") or "").query)
            if "citation_for_view" in query:
                owner, _, self.paper = query["citation_for_view"][0].partition(":")
                if owner != USER or not self.paper:
                    raise ScholarError("Unexpected Google Scholar profile or paper identifier")
            elif self.paper and "gsc_a_ac" in classes:
                self.count_text = ""

    def handle_data(self, text):
        if self.count_text is not None:
            self.count_text += text

    def handle_endtag(self, tag):
        if tag == "tr":
            self.in_row = False
            self.count_text = None
        elif tag == "a" and self.count_text is not None:
            # Scholar leaves the link empty for papers with no citations.
            value = self.count_text.strip() or "0"
            if not value.isdecimal():
                raise ScholarError(f"Invalid citation count for {self.paper}")
            self.counts[self.paper] = int(value)
            self.count_text = None


def cited_by(page):
    rows = PublicationRows()
    rows.feed(page)
    rows.close()
    if not rows.counts:
        raise ScholarError("No readable publication rows on the returned page")
    return rows.counts


def read_counts():
    """The "Cited by" count of each paper in PAPERS; None for a paper that the profile does not show."""
    found = cited_by(fetch(MOST_CITED))
    if any(paper not in found for paper in PAPERS.values()):
        found = {**cited_by(fetch(NEWEST)), **found}
    return {key: found.get(paper) for key, paper in PAPERS.items()}


def update(target, today):
    try:
        with open(target, encoding="utf-8") as file:
            previous = json.load(file)
    except FileNotFoundError:
        previous = {}

    try:
        counts = read_counts()
    except ScholarError as problem:
        last_read = previous.get("checked") or previous.get("updated") or "unknown"
        print(f"::error::Citation refresh failed ({problem}). No data written. Last read: {last_read}.")
        return 1

    for key, count in counts.items():
        if count is None:
            print(f"::error::Paper '{key}' ({PAPERS[key]}) is not on the Scholar profile page any more.")
            return 1
        if count == 0 and previous.get(key, 0) > 0:
            print(f"::error::Paper '{key}' dropped from {previous[key]} citations to 0; not writing that.")
            return 1

    changed = any(previous.get(key) != count for key, count in counts.items())
    # "updated" is the day the counts last changed, "checked" the day they were last read.
    updated = today.isoformat() if changed else previous.get("updated", today.isoformat())
    with open(target, "w", encoding="utf-8") as file:
        json.dump({**counts, "updated": updated, "checked": today.isoformat()}, file, indent=2)
        file.write("\n")
    print("Updated:" if changed else "No change:", counts)
    return 0


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: update_citations.py <citations.json>")
    return update(sys.argv[1], datetime.datetime.now(datetime.timezone.utc).date())


if __name__ == "__main__":
    sys.exit(main())
