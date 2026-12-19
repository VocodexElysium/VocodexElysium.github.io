"""Offline checks for the website's Scholar snapshot."""

import datetime
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import update_citations as updater


def row(key, value):
    paper = updater.PAPERS[key]
    return f"""
        <tr data-test="1" class="gsc_a_tr" >
          <td><a href="/citations?hl=en&amp;citation_for_view={updater.USER}%3A{paper}">Paper</a></td>
          <td><a class="gs_ibl gsc_a_ac" href="/scholar"> {value} </a></td>
        </tr>"""


class CitationTests(unittest.TestCase):
    today = datetime.date(2026, 12, 19)
    counts = {"amphion": 10, "yue2": 2, "foleycrafter": 11}

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "citations.json"
        self.before = json.dumps(dict(self.counts, updated="2026-10-01", checked="2026-10-02"))
        self.target.write_text(self.before)
        self.page = "".join(row(k, v) for k, v in self.counts.items())
        self.log = io.StringIO()

    def refresh(self):
        # Keep simulated failure annotations out of the Actions log.
        with redirect_stdout(self.log):
            return updater.update(self.target, self.today)

    def test_unchanged_counts_only_advance_checked(self):
        with patch.object(updater, "fetch", return_value=self.page) as fetch:
            self.assertEqual(self.refresh(), 0)
        fetch.assert_called_once_with(updater.MOST_CITED)
        self.assertEqual(json.loads(self.target.read_text()),
                         dict(self.counts, updated="2026-10-01", checked="2026-12-19"))

    def test_missing_paper_on_first_list_and_real_decrease(self):
        first = row("amphion", 9) + row("yue2", 2)
        with patch.object(updater, "fetch", side_effect=[first, row("foleycrafter", 11)]) as fetch:
            self.assertEqual(self.refresh(), 0)
        self.assertEqual([c.args[0] for c in fetch.call_args_list], [updater.MOST_CITED, updater.NEWEST])
        self.assertEqual(json.loads(self.target.read_text()),
                         dict(self.counts, amphion=9, updated="2026-12-19", checked="2026-12-19"))

    def test_refusal_is_a_failure_even_without_a_previous_snapshot(self):
        refusal = HTTPError(updater.MOST_CITED, 403, "Forbidden", {}, None)
        with patch("urllib.request.urlopen", side_effect=refusal) as request:
            self.assertNotEqual(self.refresh(), 0)
            request.assert_called_once()
            self.assertEqual(self.target.read_text(), self.before)
            self.assertIn("HTTP 403", self.log.getvalue())
            self.target.unlink()
            self.assertNotEqual(self.refresh(), 0)
            self.assertFalse(self.target.exists())

    def test_invalid_results_leave_the_snapshot_intact(self):
        for case, page in {
            "no rows": "<title>No publications</title>",
            "other profile": self.page.replace(updater.USER, "OTHER"),
            "missing paper": row("yue2", 2),
            "invalid count": self.page.replace("> 11 <", "> unavailable <"),
            "positive count to zero": self.page.replace("> 11 <", "> 0 <"),
        }.items():
            with self.subTest(case=case), patch.object(updater, "fetch", return_value=page):
                self.assertNotEqual(self.refresh(), 0)
                self.assertEqual(self.target.read_text(), self.before)


if __name__ == "__main__":
    unittest.main()
