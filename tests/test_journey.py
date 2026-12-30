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

from college_planner import major_explorer, major_research, store
from college_planner.content import ROOT
from college_planner.server import LocalApp


class JourneyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "tmp").mkdir(exist_ok=True)
        cls.directory = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        cls.patchers = [patch.object(store, "DATABASE", Path(cls.directory.name) / "test.sqlite"),
                        patch.object(store, "SEED_FILE", Path(cls.directory.name) / "seed.json"),
                        patch.object(store, "HARSHA_DATA", Path(cls.directory.name) / "harsha")]
        for patcher in cls.patchers:
            patcher.start()
        store.SEED_FILE.write_text(json.dumps({"profile": {"name": "Example student", "stage": "High-school junior", "housing": "Dorm", "budget": "30000", "loan_free": True},
                                              "parent_answers": {"plan": "Completes familiar tasks"}, "tasks": [["Review courses", "Parent", "Check prerequisites"]]}), encoding="utf-8")
        report_dir = store.HARSHA_DATA / "reports"
        report_dir.mkdir(parents=True)
        (report_dir / "stem-pathways.html").write_text("<h1>Example private research</h1>", encoding="utf-8")
        (report_dir / "missouri-st.html").write_text("<h1>Example college report</h1>", encoding="utf-8")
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

    def test_port_has_a_single_workspace(self):
        with self.assertRaises(OSError):
            with LocalApp(self.app.server_port):
                self.fail("A second workspace accepted the same port")

    def test_profile_lifecycle_and_guidance(self):
        parent = build_opener(HTTPCookieProcessor(CookieJar()))
        student = build_opener(HTTPCookieProcessor(CookieJar()))
        other = build_opener(HTTPCookieProcessor(CookieJar()))
        password = "example-local-password"
        store.add_family_account("parent-one", "Parent", password, "parent")
        store.add_family_account("student-one", "Student", password, "student")
        with store.database(write=True) as conn:
            other_id = conn.execute("INSERT INTO profiles(fields, updated) VALUES (?, ?)", (store.encode({"name": "Another student"}), store.stamp())).lastrowid
            conn.execute("INSERT INTO accounts(profile_id, username, name, role, password) VALUES (?, 'parent-two', 'Second parent', 'parent', ?)",
                         (other_id, store.password_hash(password)))
        credentials = {"username": "parent-one", "password": password}
        with parent.open(self.base + "/login", timeout=10) as response:
            self.assertEqual(response.headers["Referrer-Policy"], "same-origin")
            self.assertNotIn("/signup", response.read().decode())
        self.request(parent, "/signup?seed=harsha", expected=404)
        self.request(parent, "/signup", credentials, source="/login", expected=404)
        _, rejected = self.request(parent, "/login", credentials, expected=400,
                                   headers={"Origin": "https://another-site.example", "Sec-Fetch-Site": "cross-site"})
        self.assertIn("Open the application locally", rejected)
        _, dashboard = self.request(parent, "/login", credentials,
                                    headers={"Origin": self.base, "Sec-Fetch-Site": "same-origin"})
        self.assertIn("Example student", dashboard)
        self.assertIn("$30,000", dashboard)
        self.assertIn("This quarter", dashboard)
        self.assertIn('href="/library/stem-pathways"', dashboard)

        self.request(parent, "/invite", {}, source="/profile", expected=404)
        self.request(student, "/login", {"username": "student-one", "password": password})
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
        _, other_dashboard = self.request(other, "/login", {"username": "parent-two", "password": password})
        self.assertNotIn('href="/library/stem-pathways"', other_dashboard)
        _, other_profile = self.request(other, "/profile")
        self.assertNotIn("A written checklist with examples", other_profile)
        self.request(other, "/reports/1", expected=404)
        self.request(other, "/library/research", expected=404)
        self.request(other, "/library/stem-pathways", expected=404)
        self.request(other, "/library/missouri-st.html", expected=404)
        self.request(other, "/modules/aid/4", expected=404)

        _, guides = self.request(student, "/reports?q=FAFSA")
        self.assertIn("/library/stem-pathways", guides)
        self.assertLess(guides.index("/library/stem-pathways"), guides.index("Saved guidance snapshots"))
        _, research = self.request(student, "/library/stem-pathways")
        self.assertIn("Example private research", research)
        self.assertIn('href="/library/missouri-st.html"', guides)
        _, college_report = self.request(student, "/library/missouri-st.html")
        self.assertIn("Example college report", college_report)
        self.exercise_major_exploration(parent, student, other)
        self.assertIn("Results for FAFSA", guides)
        self.assertIn("https://studentaid.gov/apply-for-aid/fafsa", guides)
        self.assertNotIn("Ask AI", guides)
        self.request(student, "/ai", expected=404)
        self.request(student, "/ai/key", {"api_key": "unused"}, source="/reports", expected=404)
        self.request(student, "/logout", {}, source="/")
        _, logged_out = self.request(student, "/profile")
        self.assertIn("Sign in", logged_out)

        with self.assertRaises(store.InputError):
            store.reset_family_password("parent", "short")
        self.assertEqual(store.reset_family_password("parent", "new-example-password"), "parent-one")
        _, expired = self.request(parent, "/profile")
        self.assertIn("Sign in", expired)
        self.request(parent, "/login", credentials, expected=401)
        _, restored = self.request(parent, "/login", {"username": "parent-one", "password": "new-example-password"})
        self.assertIn("Example student", restored)
        _, other_profile = self.request(other, "/profile")
        self.assertIn("Another student", other_profile)

    def exercise_major_exploration(self, parent, student, other):
        route = major_explorer.START
        questions = route + "/questions"
        review = f"{questions}?step={major_explorer.COUNT}"
        response = route + "/response"
        self.request(other, major_explorer.REPORT, expected=404)
        self.request(other, questions, expected=404)
        self.request(other, response, expected=404)
        _, parent_questionnaires = self.request(parent, "/questionnaire")
        self.assertIn(route, parent_questionnaires)
        _, guide = self.request(parent, major_explorer.REPORT)
        self.assertIn("AP Precalculus and Spanish II", guide)
        self.assertIn("Try the work on a small scale", guide)
        self.assertIn('id="dual-ee"', guide)
        self.assertIn('id="campus-pu"', guide)
        self.assertIn('id="preview-electrical"', guide)
        self.assertIn("University of Colorado PhET circuit simulator", guide)
        self.assertIn("Engineering Technology Management (Machine Systems)", guide)
        self.assertIn("Robotics and Autonomous Systems BS in Salina", guide)
        self.assertIn(f'href="{major_explorer.question_url(major_explorer.PRIORITY_START)}"', guide)
        self.assertGreater(major_explorer.COUNT, 50)
        for _, question in major_explorer.QUESTIONS:
            self.assertIn(f'id="{question["reading"]}"', guide)
        for major_id in major_research.REPORT_MAJORS:
            self.assertIn(f'id="{major_id}"', guide)
        self.assertLess(guide.index('id="core"'), guide.index('id="combinations"'))
        self.assertNotIn('id="nursing"', guide)
        self.assertNotIn('id="food"', guide)
        self.assertNotIn('id="biology"', guide)
        _, first = self.request(parent, questions)
        original = re.search(r'name="original" value="([a-f0-9]+)"', first).group(1)
        selected_fields = {"step": 0, "choice": 2, "original": original, "revisit": "yes", "direction": "pause"}
        _, paused = self.request(parent, questions, selected_fields, source=questions)
        self.assertIn("Draft saved", paused)
        _, resumed = self.request(student, questions)
        self.assertIn('value="2" checked', resumed)
        self.assertIn("Help with this question", resumed)
        self.request(student, questions, selected_fields, source=questions, expected=400)
        self.request(parent, response, expected=404)
        exposure_step = major_explorer.PREVIEW_START
        exposure_page = f"{questions}?step={exposure_step}"
        _, exposure = self.request(student, exposure_page)
        self.assertIn(major_explorer.REPORT + "#preview-electrical", exposure)
        original_exposure = re.search(r'name="original" value="([a-f0-9]+)"', exposure).group(1)
        self.request(student, questions, {"step": exposure_step, "choice": 0, "original": original_exposure,
                                          "direction": "review"}, source=exposure_page)
        experience_step = next(index for index, (_, q) in enumerate(major_explorer.QUESTIONS) if q["id"] == "tried-hands-on")
        experience_page = major_explorer.question_url(experience_step)
        _, experience = self.request(student, experience_page)
        self.assertIn('type="checkbox" name="choice_0"', experience)
        self.assertIn("Choose any that fit", experience)
        self.assertIn('name="practice_activity"', experience)
        original = re.search(r'name="original" value="([a-f0-9]+)"', experience).group(1)
        experience_form = {"step": experience_step, "original": original, "choice_0": 0, "choice_2": 2,
                           "practice_activity": "CAD on a computer", "note": "Adjusted a camera bracket", "direction": "review"}
        self.request(student, questions, experience_form, source=experience_page)
        _, saved_experience = self.request(parent, experience_page)
        self.assertIn('name="choice_0" value="0" checked', saved_experience)
        self.assertIn('name="choice_2" value="2" checked', saved_experience)
        self.assertIn("Adjusted a camera bracket", saved_experience)

        practice_forms = {}
        for step in range(experience_step + 1, experience_step + 5):
            practice_url = major_explorer.question_url(step)
            _, practice = self.request(student, practice_url)
            self.assertIn("CAD on a computer", practice)
            self.assertIn("Adjusted a camera bracket", practice)
            original = re.search(r'name="original" value="([a-f0-9]+)"', practice).group(1)
            reference = re.search(r'name="shown_activity" value="([a-f0-9]+)"', practice).group(1)
            practice_forms[step] = {"step": step, "original": original, "shown_activity": reference, "direction": "next"}
        self.request(student, questions, practice_forms[experience_step + 1] | {"choice": 7},
                     source=major_explorer.question_url(experience_step + 1))
        self.request(student, questions, practice_forms[experience_step + 2] | {"choice_0": 0},
                     source=major_explorer.question_url(experience_step + 2))
        original = re.search(r'name="original" value="([a-f0-9]+)"', saved_experience).group(1)
        self.request(parent, questions, experience_form | {"original": original, "practice_activity": "A circuit in a simulator",
                     "note": "Opened and closed a switch"}, source=experience_page)
        self.request(student, questions, practice_forms[experience_step + 3] | {"choice": 1},
                     source=major_explorer.question_url(experience_step + 3), expected=400)

        later_step = experience_step + 2
        earlier_url = major_explorer.question_url(later_step)
        _, updated_practice = self.request(student, earlier_url)
        self.assertIn("CAD on a computer", updated_practice)
        self.assertIn("Use the current activity for this answer (A circuit in a simulator)", updated_practice)
        original = re.search(r'name="original" value="([a-f0-9]+)"', updated_practice).group(1)
        reference = re.search(r'name="shown_activity" value="([a-f0-9]+)"', updated_practice).group(1)
        self.request(student, questions, {"step": later_step, "original": original, "shown_activity": reference,
                     "choice_1": 1, "use_current_activity": "yes", "direction": "next"}, source=earlier_url)

        shortlist_step = next(index for index, (_, q) in enumerate(major_explorer.QUESTIONS) if q["id"] == "activity-shortlist")
        shortlist_url = major_explorer.question_url(shortlist_step)
        _, shortlist = self.request(parent, shortlist_url)
        self.assertIn("Choose up to 3", shortlist)
        original = re.search(r'name="original" value="([a-f0-9]+)"', shortlist).group(1)
        shortlist_form = {"step": shortlist_step, "original": original, "choice_0": 0, "choice_1": 1, "choice_3": 3,
                          "direction": "next"}
        _, too_many = self.request(parent, questions, shortlist_form | {"choice_4": 4}, source=shortlist_url, expected=400)
        self.assertIn("Uncheck any extras", too_many)
        self.assertIn('name="choice_4" value="4" checked', too_many)
        _, mixed_uncertainty = self.request(parent, questions, shortlist_form | {"choice_7": 7}, source=shortlist_url, expected=400)
        self.assertIn("by itself", mixed_uncertainty)
        _, first_activity = self.request(parent, questions, shortlist_form, source=shortlist_url)
        self.assertIn("Activities you picked", first_activity)
        self.assertIn("Draw or adjust a camera mount in CAD", first_activity)
        self.assertIn('type="radio" name="choice"', first_activity)
        original = re.search(r'name="original" value="([a-f0-9]+)"', first_activity).group(1)
        priority_url, priorities = self.request(parent, questions, {"step": shortlist_step + 1, "choice": 1,
                                                "original": original, "direction": "priorities"},
                                                source=major_explorer.question_url(shortlist_step + 1))
        self.assertTrue(priority_url.endswith(major_explorer.question_url(major_explorer.PRIORITY_START)))
        self.assertIn("What would you like to explore first now?", priorities)

        _, review_body = self.request(student, review)
        self.assertIn("Marked to revisit", review_body)
        reviewed = re.search(r'name="reviewed" value="([a-f0-9]+)"', review_body).group(1)
        self.request(parent, route + "/submit", {"reviewed": reviewed}, source=review, expected=400)
        self.request(parent, route + "/submit", {"reviewed": reviewed, "confirm": "yes"}, source=review)
        _, downloaded = self.request(student, response)
        _, parent_download = self.request(parent, response)
        self.assertEqual(parent_download, downloaded)
        on_disk = major_explorer.response_path().read_text(encoding="utf-8")
        self.assertEqual(on_disk, downloaded)
        payload = json.loads(downloaded)
        self.assertEqual(len(payload["responses"]), major_explorer.COUNT)
        self.assertEqual(payload["responses"][0]["choices"], ["A phone stand I draw in 3D"])
        self.assertTrue(payload["responses"][0]["revisit"])
        self.assertEqual(payload["responses"][1]["status"], "skipped")
        self.assertEqual(payload["responses"][exposure_step]["choices"], ["I haven’t seen how a circuit works yet"])
        self.assertEqual(payload["responses"][exposure_step + 1]["status"], "skipped")
        self.assertEqual(payload["responses"][experience_step]["selection_mode"], "multiple")
        self.assertEqual(len(payload["responses"][experience_step]["choices"]), 2)
        self.assertEqual(payload["responses"][experience_step + 1]["practice_context"],
                         {"activity": "CAD on a computer", "example": "Adjusted a camera bracket"})
        self.assertEqual(payload["responses"][experience_step + 1]["choices"], ["This activity didn’t involve small parts or tools"])
        self.assertEqual(payload["responses"][experience_step + 2]["practice_context"],
                         {"activity": "A circuit in a simulator", "example": "Opened and closed a switch"})
        self.assertNotIn("practice_context", payload["responses"][experience_step + 3])
        self.assertEqual(len(payload["next_session"]["activity_shortlist"]["choices"]), 3)
        self.assertEqual(payload["next_session"]["activity_to_try_first"]["choices"],
                         ["Check what makes a light circuit turn on or off"])
        self.request(other, response, expected=404)
        _, profile = self.request(parent, "/profile")
        self.assertIn(response, profile)

if __name__ == "__main__":
    unittest.main()
