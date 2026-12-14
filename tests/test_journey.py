"""Regression tests for the shared profile, record boundaries and local guides."""

from http.cookiejar import CookieJar
from pathlib import Path
import json
import re
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from college_planner import store
from college_planner.content import ROOT
from college_planner.server import LocalApp


class JourneyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "tmp").mkdir(exist_ok=True)
        cls.directory = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        cls.patchers = [patch.object(store, "DATABASE", Path(cls.directory.name) / "test.sqlite"),
                        patch.object(store, "SEED_FILE", Path(cls.directory.name) / "seed.json")]
        for patcher in cls.patchers:
            patcher.start()
        store.SEED_FILE.write_text(json.dumps({"profile": {"name": "Example student", "stage": "High-school junior", "housing": "Dorm", "budget": "30000", "loan_free": True},
                                              "parent_answers": {"plan": "Completes familiar tasks"}, "tasks": [["Review courses", "Parent", "Check prerequisites"]]}), encoding="utf-8")
        cls.app = LocalApp(0)
        cls.thread = threading.Thread(target=cls.app.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.app.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.app.shutdown()
        cls.app.server_close()
        cls.thread.join()
        for patcher in cls.patchers:
            patcher.stop()
        cls.directory.cleanup()

    def request(self, browser, path, fields=None, source=None, expected=200, headers=None):
        if fields is not None:
            _, contents = self.request(browser, source or path)
            csrf = re.search(r'name="csrf" value="([a-f0-9]+)"', contents).group(1)
            data = urlencode({"csrf": csrf, **fields}).encode()
        else:
            data = None
        try:
            result = browser.open(Request(self.base + path, data=data, headers=headers or {}), timeout=10)
        except HTTPError as exc:
            result = exc
        with result:
            self.assertEqual(result.status, expected)
            return result.url, result.read().decode()

    def test_profile_lifecycle_and_guidance(self):
        parent = build_opener(HTTPCookieProcessor(CookieJar()))
        student = build_opener(HTTPCookieProcessor(CookieJar()))
        other = build_opener(HTTPCookieProcessor(CookieJar()))
        credentials = {"name": "Parent", "username": "parent-one", "password": "example-local-password", "seed": "harsha", "role": "parent"}
        with parent.open(self.base + "/signup?seed=harsha", timeout=10) as response:
            self.assertEqual(response.headers["Referrer-Policy"], "same-origin")
        _, rejected = self.request(parent, "/signup", credentials, expected=400,
                                   headers={"Origin": "https://another-site.example", "Sec-Fetch-Site": "cross-site"})
        self.assertIn("Open the application locally", rejected)
        _, dashboard = self.request(parent, "/signup", credentials,
                                    headers={"Origin": self.base, "Sec-Fetch-Site": "same-origin"})
        self.assertIn("Example student", dashboard)
        self.assertIn("$30,000", dashboard)
        self.assertIn("This quarter", dashboard)

        _, receipt = self.request(parent, "/invite", {}, source="/profile")
        invite = re.search(r"<code>([^<]+)</code>", receipt).group(1)
        self.request(student, "/signup", {"name": "Student", "username": "student-one", "password": "example-local-password", "invite": invite})
        _, form = self.request(student, "/questionnaire")
        self.assertIn("Student questionnaire", form)
        self.request(student, "/questionnaire", {"step": 4, "answer": "A written checklist with examples", "direction": "next"})
        _, student_draft = self.request(student, "/questionnaire?step=4")
        self.assertIn("A written checklist with examples", student_draft)
        _, shared_before = self.request(parent, "/profile")
        self.assertNotIn("A written checklist with examples", shared_before)
        _, shared_after = self.request(student, "/questionnaire/submit", {}, source="/questionnaire?step=14")
        self.assertIn("A written checklist with examples", shared_after)
        self.assertIn("Completes familiar tasks", shared_after)
        _, guidance = self.request(parent, "/modules/courses")
        self.assertIn("A written checklist with examples", guidance)

        _, aid = self.request(parent, "/modules/aid/new", {"title": "Example residency estimate", "cost": "39000", "grants": "8000", "loans": "5000", "term": "2028–29"})
        self.assertIn("Example residency estimate", aid)
        _, aid_summary = self.request(parent, "/modules/aid")
        self.assertIn("$31,000", aid_summary)
        self.assertIn("$1,000 over the ceiling", aid_summary)
        self.request(parent, "/modules/applications/checklist", {}, source="/modules/applications")
        self.request(parent, "/modules/applications/checklist", {}, source="/modules/applications")
        _, guide = self.request(parent, "/modules/applications")
        self.assertEqual(guide.count("Review Common App profile"), 2)  # One record and the reference checklist.

        _, snapshot = self.request(parent, "/reports", {}, source="/reports")
        self.assertIn("A written checklist with examples", snapshot)
        _, exported = self.request(parent, "/export")
        exported_profile = json.loads(exported)
        self.assertEqual(exported_profile["submissions"]["student"]["answers"]["new"], "A written checklist with examples")
        self.request(other, "/signup", {"name": "Second parent", "student_name": "Another student", "username": "parent-two", "password": "example-local-password", "role": "parent"})
        _, other_profile = self.request(other, "/profile")
        self.assertNotIn("A written checklist with examples", other_profile)
        self.request(other, "/reports/1", expected=404)
        self.request(other, "/library/research", expected=404)
        self.request(other, "/modules/aid/4", expected=404)

        _, guides = self.request(student, "/reports?q=FAFSA")
        self.assertIn("Results for FAFSA", guides)
        self.assertIn("https://studentaid.gov/apply-for-aid/fafsa", guides)
        self.assertNotIn("Ask AI", guides)
        self.request(student, "/ai", expected=404)
        self.request(student, "/ai/key", {"api_key": "unused"}, source="/reports", expected=404)
        self.request(student, "/logout", {}, source="/")
        _, logged_out = self.request(student, "/profile")
        self.assertIn("Sign in", logged_out)

if __name__ == "__main__":
    unittest.main()
