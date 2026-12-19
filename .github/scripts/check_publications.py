"""Compare the linked CV with the Researcher page without making network requests."""

import re
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = {"J": "Journal Articles", "C": "Conference and Workshop Papers", "P": "Preprints"}
ARXIV = re.compile(r"https://arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5}(?:v\d+)?)")


def key(text):
    return "".join(c for c in text.casefold() if c.isalnum())


def site_tag(group, status):
    """Translate the CV's venue lines to the site's short labels."""
    if group == "Journal Articles":
        venue = status.split(",")[0]
        return venue.removeprefix("IEEE/ACM ").removeprefix("IEEE ")
    if group == "Preprints":
        # Only the review status appears on the site.
        return re.split(r" at | to |,", status, maxsplit=1)[0]
    # Keep the conference year. The site abbreviates "Workshop at" as @.
    return status.removeprefix("Accepted at ").replace("Workshop at", "@")


def cv_papers(pdf):
    # The CV export puts the [Paper] links in reading order on each page.
    for page in pdf.pages:
        text = " ".join(page.extract_text().split())
        entries = re.findall(r'\[([JCP]\d+)\] [^“\[]+“([^”]+)\.” ([^\[]+) \[Paper\]', text)
        ids = []
        for annotation in page.get("/Annots", []):
            url = annotation.get_object().get("/A", {}).get("/URI", "")
            if match := ARXIV.match(url):
                ids.append(match[1])
        if len(entries) != len(ids):
            raise ValueError(f"CV page {page.page_number + 1} has {len(entries)} entries and {len(ids)} paper links")
        for paper_id, (label, title, status) in zip(ids, entries):
            yield paper_id, (SECTIONS[label[0]], title, status)

        stats = re.search(r"Google Scholar: .*?\(as of (\w+ \d{4})\)", text)
        revised = re.search(r"Updated (\w+ \d{4})", text)
        if stats and revised and stats[1] != revised[1]:
            print(f"::notice::The {revised[1]} CV quotes Scholar figures from {stats[1]}. "
                  "Check the totals when exporting the next CV.")


def site_papers(page):
    section = None
    for row in page.select("#publications + table tr"):
        if row.subheading:
            section = row.subheading.get_text(strip=True)
            continue
        title = " ".join(row.papertitle.get_text().split())
        links = row.find_all("a", href=ARXIV)
        if len(links) != 1:
            raise ValueError(f"Expected one arXiv link for {title}")
        yield ARXIV.match(links[0]["href"])[1], (section, title, row.select_one(".tag").get_text(strip=True))


def by_id(records):
    papers = {}
    for paper_id, entry in records:
        if paper_id in papers:
            raise ValueError(f"Duplicate publication link for arXiv {paper_id}")
        papers[paper_id] = entry
    if not papers:
        raise ValueError("No publications found. Check the CV and website formats.")
    return papers


def check(cv, site):
    for paper_id in sorted(cv.keys() | site.keys()):
        if paper_id not in cv or paper_id not in site:
            missing = "CV" if paper_id not in cv else "Researcher page"
            yield f"Missing from {missing}: arXiv {paper_id}"
            continue
        group, title, status = cv[paper_id]
        section, heading, tag = site[paper_id]
        if key(heading) != key(title):
            yield f"Title mismatch for arXiv {paper_id}: {title} / {heading}"
        if section != group or key(tag) != key(site_tag(group, status)):
            yield f"{title} — CV: {group} ({status}) / website: {section} ({tag})"


if __name__ == "__main__":
    home = BeautifulSoup((ROOT / "index.html").read_text(encoding="utf-8"), "html.parser")
    if not home.find("a", href="resume/resume_EN.pdf"):
        raise SystemExit("Check the homepage CV link.")
    cv = by_id(cv_papers(PdfReader(ROOT / "resume/resume_EN.pdf")))
    page = BeautifulSoup((ROOT / "researcher.html").read_text(encoding="utf-8"), "html.parser")
    problems = list(check(cv, by_id(site_papers(page))))
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"All {len(cv)} publications match the linked CV.")
