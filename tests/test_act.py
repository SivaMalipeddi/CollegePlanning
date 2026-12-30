"""ACT dashboard checks with synthetic sessions and isolated family accounts."""
from http.cookiejar import CookieJar
import json
from pathlib import Path
import re
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request

from college_planner import act, store
from college_planner.server import LocalApp


def backup(indices):
    data = {"course": "Harsha Reading Studio 2", "progress": {"version": 2, "sets": [None] * 4},
            "details": [], "summary": []}
    for i in indices:
        title = f"Example {i}"
        day = "2026-01-08T1"
        data["progress"]["sets"][i] = dict(start=day + str(i) + ":00:00Z", finish=day + str(i) + ":15:00Z",
            deferred=True, familiar=False, help=False, distraction=False, book=True, setting=0, done=True,
            pauses=1, read=300000, answer=600000, reflection="Private thought",
            items=[dict(a=0, p=[1]) for _ in range(9)])
        data["summary"].append(dict(title=title, k=i, score=8, proof=8, uncertain=1))
        data["details"].append(dict(title=title, answers=[
            dict(number=j+1, skill="Inference", choice="One", answer="Two" if not j else "One",
                 evidence=[1], suggested=[1], afterClue="Two") for j in range(9)]))
    return data


def round_three_backup(indices, pending=()):
    data = {"course": "Harsha Reading Studio 3", "progress": {"version": 3, "sets": [None] * 5},
            "summary": []}
    for k in indices:
        finish = f"2026-01-08T1{k}:05:00Z"
        reviewed = None if k in pending else f"2026-01-08T1{k}:10:00Z"
        group = dict(phase="done", start=f"2026-01-08T1{k}:00:00Z", finish=finish, reviewed=reviewed,
                     setting=0, familiar=k == 2, help=False, interrupted=False, pauses=1, read=20000,
                     notes="Private notes", items=[])
        data["progress"]["sets"][k] = group
        summary = dict(k=k, title=f"Passage {k+1}", finish=finish, reviewed=reviewed)
        data["summary"].append(summary)
        if not reviewed:
            summary["pendingReview"] = True
            continue
        summary.update(mode=("Guided steps", "Standard choices", "Later check")[k//2],
                       start=group["start"], familiar=group["familiar"], help=False, interrupted=False,
                       score=4, unsure=1, matched=4 if k < 2 else None, read=20000, ms=120000, answers=[])
        for j in range(5):
            confidence = "Sure" if j else "Unsure"
            item = dict(a=0, confidence=confidence, refs=[1] if k < 2 and j != 1 else [], noRef=k < 2 and j == 1)
            answer = dict(number=j+1, skill="Detail", choice="One", answer="One" if j else "Two",
                          correct=bool(j), confidence=confidence, afterClue=None if j else "Two")
            if k < 2:
                answer.update(selected=item["refs"], suggested=[1], match=j != 1, prediction="Private prediction")
            group["items"].append(item)
            summary["answers"].append(answer)
    return data


def round_four_backup(indices):
    data = {"course": "Harsha Reading Studio 4", "progress": {"version": 1, "sets": []}, "summary": []}
    for i in indices:
        mode, total = act.ROUND_FOUR_PASSAGES[i]
        start, finish, reviewed = [f"2026-01-08T12:{m:02}:00Z" for m in (0, 5, 10)]
        exposure = {0: "Repeat", 4: "Unknown"}.get(i, "New")
        group = dict(i=i, setting="Alone", exposure=exposure, help=False, interrupt=False, start=start,
                     finish=finish, reviewed=reviewed, read=30000, answer=90000, pauses=1, items=[])
        data["progress"]["sets"].append(group)
        summary = dict(passage=i+1, title=f"Sample {i+1}", mode=mode, start=start, submitted=finish,
                       reviewed=reviewed, setting="Alone", exposure=exposure, help=False, interruption=False,
                       readMs=30000, answerMs=90000, activeMs=120000, pauses=1, unsure=1,
                       total=total, first=total-1, retries=1, recovered=1, refresher="Yes" if i >= 4 else None,
                       gist="Private notes", answers=[])
        data["summary"].append(summary)
        for j in range(total):
            confidence = "Sure" if j else "Unsure"
            group["items"].append(dict(a=0, conf=confidence, retry=None if j else 1))
            summary["answers"].append(dict(skill="Comparison" if i == 6 else "Detail",
                                           choice="Private choice", key="Private choice" if j else "Other",
                                           correct=bool(j), confidence=confidence, afterClue=None if j else "Other"))
    return data


class PracticeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.enterContext(patch.multiple(store, DATABASE=folder/"test.sqlite", HARSHA_DATA=folder,
                                         SEED_FILE=folder/"seed.json"))
        self.app = LocalApp(0)
        thread = threading.Thread(target=self.app.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)
        self.url = f"http://127.0.0.1:{self.app.server_port}"
        self.browser = build_opener(HTTPCookieProcessor(CookieJar()))
        self.other = build_opener(HTTPCookieProcessor(CookieJar()))
        self.student = build_opener(HTTPCookieProcessor(CookieJar()))
        password = store.password_hash("local-example")
        with store.database(write=True) as conn:
            for i in [1, 2]:
                conn.execute("INSERT INTO profiles(id,fields,seed,updated) VALUES (?,?,?,?)",
                             (i, store.encode({"name":"Test"}), int(i == 1), store.stamp()))
            for i, user, role in [(1, "parent", "parent"), (1, "student", "student"), (2, "other", "parent")]:
                conn.execute("INSERT INTO accounts(profile_id,username,name,role,password) VALUES (?,?,?,?,?)",
                             (i, user, user, role, password))
        for browser, name in [(self.browser,"parent"), (self.other,"other"), (self.student,"student")]:
            self.send("/login", {"username":name, "password":"local-example"}, browser=browser, source="/login")

    def send(self, path, fields=None, *, browser=None, source="/act", expected=200, upload=None, csrf=None):
        client = browser or self.browser
        data = None
        headers = {}
        if fields is not None or upload is not None:
            if not csrf:
                page = self.send(source, browser=client)
                csrf = re.search('name="csrf" value="([^"]+)"', page).group(1)
            if upload is not None:
                headers["Content-Type"] = "multipart/form-data; boundary=boundary1"
                data = ('--boundary1\r\nContent-Disposition: form-data; name="csrf"\r\n\r\n' + csrf +
                        '\r\n--boundary1\r\nContent-Disposition: form-data; name="backup"; filename="sample.json"\r\n'
                        'Content-Type: application/json\r\n\r\n' + json.dumps(upload) + '\r\n--boundary1--\r\n').encode()
            else:
                data = urlencode(dict(fields, csrf=csrf)).encode()
        try:
            response = client.open(Request(self.url+path, data=data, headers=headers), timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            self.assertEqual(response.status, expected)
            return response.read().decode()

    def test_entries_and_profile_boundaries(self):
        self.assertIn("Sign in", self.send("/act",browser=build_opener()))
        record = dict(title="<Lesson>",subject="English",kind="Practice set",day="2025-03-02",
                      setting="Supervised",score="3",total="5",hits0="1",count0="3")
        page = self.send("/act/new",record)
        self.assertIn("&lt;Lesson&gt;",page)
        self.assertIn("2 missed out of 3",page)
        self.assertIn("3/5 · 60%",page)
        self.assertNotIn("&lt;Lesson&gt;",self.send("/act?subject=english", browser=self.other))
        self.assertIn("&lt;Lesson&gt;",self.send("/act/1", browser=self.student))
        for route in ["/act/1", "/act/1/archive"]:
            self.send(route,record, browser=self.other,expected=404)
        self.send("/act/new",record|dict(score=8), expected=400)
        self.send("/act/new",record|dict(scale=30), expected=400)
        self.send("/act/new",record|dict(hits0=0,count0=4), expected=400)
        self.send("/act/1",record|dict(title="Repeating", repeat="on"))
        self.assertFalse(act.comparable(json.loads(self.send("/export"))["act_sessions"][0]["fields"]))
        self.assertNotIn("Repeating",self.send("/act/1/archive",{"state":"1"}))
        self.assertIn("Repeating",self.send("/act/1/archive",{"state":"0"}))
        self.assertEqual(json.loads(self.send("/export",browser=self.other))["act_sessions"],[])

    def test_import_round_two(self):
        data = backup([1,0])
        self.send("/act/import", upload=data, csrf="bad",expected=400)
        self.send("/act/import", upload=data,browser=self.other,expected=404)
        self.assertIn("imported: 2", self.send("/act/import",upload=data))
        self.assertIn("imported: 0", self.send("/act/import",upload=data))
        conflict = backup([2,1])
        conflict["progress"]["sets"][1]["setting"]=2
        self.send("/act/import",upload=conflict,expected=400)
        self.assertEqual(len(json.loads(self.send("/export"))["act_sessions"]),2)
        page=self.send("/act/import",upload=backup([3,2,1,0]))
        self.assertIn("First two 16/18 in 30:00",page)
        self.assertIn("32/36",page)
        self.assertIn("Booklet",page)
        self.assertNotIn("Private thought",self.send("/export"))
        self.send("/act/1",expected=404)
        self.send("/act/import",upload={"course":"other"},expected=400)
        malformed = backup([1])
        malformed["details"][0]["answers"][0]["answer"]="One"
        self.send("/act/import",upload=malformed,expected=400)

    def test_student_import_round_three(self):
        partial = round_three_backup([0, 1], pending=[1])
        page = self.send("/act/import", upload=partial, browser=self.student)
        self.assertIn("imported: 1", page)
        self.assertIn("3/5 correct with a suggested sentence", page)
        self.assertIn("0:20 reading", page)
        self.assertNotIn("Passage 2", page)
        complete = round_three_backup([4, 3, 2, 1, 0])
        page = self.send("/act/import", upload=complete, browser=self.student)
        self.assertIn("imported: 4", page)
        self.assertIn("Round 3 progress 5/5", page)
        self.assertIn("20/25 correct on the first try", page)
        self.assertIn("Later check", page)
        self.assertIn("imported: 0", self.send("/act/import", upload=complete))
        exported = self.send("/export")
        self.assertNotIn("Private", exported)
        rows = {r["source_key"]: r["fields"] for r in json.loads(exported)["act_sessions"]}
        self.assertEqual(len(rows), 5)
        self.assertNotIn("evidence", rows["round3-3"])
        self.assertFalse(act.comparable(rows["round3-3"]))
        self.assertEqual(rows["round3-5"]["skills"], {"Exact detail": [4, 5]})
        self.assertEqual(rows["round3-5"]["seconds"], 120)
        self.assertEqual(json.loads(self.send("/export", browser=self.other))["act_sessions"], [])

    def test_round_three_validation(self):
        pending = round_three_backup([0], pending=[0])
        self.assertIn("Finish reviewing", self.send("/act/import", upload=pending, expected=400))
        malformed = round_three_backup([0, 1])
        malformed["summary"][1]["score"] = 5
        self.send("/act/import", upload=malformed, expected=400)
        malformed["progress"]["version"] = 2
        malformed["summary"][1]["score"] = 4
        self.send("/act/import", upload=malformed, expected=400)
        self.assertEqual(json.loads(self.send("/export"))["act_sessions"], [])
        self.send("/act/import", upload=round_three_backup([0]))
        conflict = round_three_backup([1, 0])
        conflict["summary"][1]["title"] = "A different passage"
        self.send("/act/import", upload=conflict, expected=400)
        self.assertEqual(len(json.loads(self.send("/export"))["act_sessions"]), 1)

    def test_round_four_import(self):
        partial = round_four_backup(range(2))
        partial["summary"].pop()
        partial["progress"]["sets"][1]["reviewed"] = None
        page = self.send("/act/import", upload=partial, browser=self.student)
        self.assertIn("Round 4 progress 1/8", page)
        self.assertNotIn("Sample 2", page)
        complete = round_four_backup(range(8))
        page = self.send("/act/import", upload=complete)
        self.assertIn("imported: 7", page)
        self.assertIn("Round 4 progress 8/8", page)
        self.assertIn("53/61 correct on the first try", page)
        self.assertIn("8/8 corrected after a clue", page)
        self.assertIn("0:30 reading", page)
        self.assertIn("imported: 0", self.send("/act/import", upload=complete))
        self.assertNotIn("Sample 8", self.send("/act?subject=english"))
        exported = self.send("/export")
        self.assertNotIn("Private", exported)
        rows = {r["source_key"]: r["fields"] for r in json.loads(exported)["act_sessions"]}
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows["round4-7"]["skills"], {"Both texts": [8, 9]})
        self.assertEqual(rows["round4-2"]["seconds"], 120)
        self.assertEqual([r["passage"] for r in rows.values() if act.comparable(r)], [2, 6, 8])
        self.assertEqual(json.loads(self.send("/export", browser=self.other))["act_sessions"], [])

    def test_round_four_validation(self):
        pending = round_four_backup([])
        self.assertIn("Finish reviewing", self.send("/act/import", upload=pending, expected=400))
        for change in ({"first": 9}, {"recovered": 0}, {"reviewed": None}, {"passage": 1}):
            data = round_four_backup(range(2))
            data["summary"][1].update(change)
            self.send("/act/import", upload=data, expected=400)
        self.assertEqual(json.loads(self.send("/export"))["act_sessions"], [])

    def test_round_one_and_official(self):
        answer = dict(skill="Purpose",firstChoice="A",bestChoice="A",firstEvidence=[1],
                      suggestedEvidence=[1,2],hintBeforeAnswer=True)
        group = dict(lesson=1,finished=True,title="Synthetic",answers=[answer],total=1,first=1,hints=1,solo=0)
        data = dict(course="Harsha Reading 1",created="2025-09-05T12:00:00Z",sets=[group])
        page=self.send("/act/import",upload=data)
        self.assertIn("0/1 correct without opening",page)
        self.assertIn("No fresh results",page)
        record = dict(title="Example ACT",subject="Reading",kind=act.OFFICIAL,day="2025-06-01",
                      setting="Independent",score="19",total="27",scale="24")
        page=self.send("/act/new",record)
        self.assertIn("24 / 36",page)
        self.assertIn("19/27 scored items",page)
        self.send("/act/new",record|dict(scale=37),expected=400)

