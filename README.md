# Yicheng Gu's Personal Website

[https://www.yichenggu.com/](https://www.yichenggu.com/)

| Page | File | Contents |
| --- | --- | --- |
| Main | `index.html` | Profile, about me, milestones, education |
| Researcher | `researcher.html` | Publications, projects, experience, services |
| Artist | `artist.html` | Coming soon |

All pages share `style.css` and `site.js`. The design is based on [Jon Barron's template](https://jonbarron.info/).

## Publication updates

When a decision is confirmed, update the paper's section, tag and venue in `researcher.html`.
Add the acceptance to the homepage milestones under the decision month. Keep earlier release
milestones, author credits and paper links intact. Refresh the affected dates in `sitemap.xml`.

After a CV or publication change, GitHub Actions compares titles, arXiv IDs, sections and status
labels with the linked PDF. It also flags citation figures dated earlier than the CV revision.
The check leaves the PDF unchanged. To run it locally with Beautiful Soup 4 and pypdf installed,
use `python3 .github/scripts/check_publications.py`.

## Citation updates

The Researcher page reads the citation counts and their last successful check date from
`citations.json` on the `scholar-stats` branch. The daily workflow in
`.github/workflows/scholar-citations.yml` keeps the last good snapshot and reports a failed run if
Google Scholar refuses the request or the data cannot be verified. The date `checked` advances
after every successful read. The date `updated` advances only when counts change.

Run the offline checks with `python3 -B -m unittest discover -s .github/scripts`.
To refresh citations with a site update, run the following from the site checkout with the path to
the data checkout, then publish the resulting change on `scholar-stats`.

```sh
python3 .github/scripts/update_citations.py /path/to/scholar-stats/citations.json
```
