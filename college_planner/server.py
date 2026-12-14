"""Loopback HTTP application for the College Journey workspace."""

from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

from . import store, views
from .content import ANSWER_OPTIONS, CHECKLISTS, HOUSING, MODULES, PROFILE_FACTS, REPORT_FILES, ROOT, STAGES, STAGE_FOCUS, STATUSES


SESSION_COOKIE = "college_journey_session"
GUEST_COOKIE = "college_journey_guest"
MAX_FORM = 750_000
STYLE = Path(__file__).with_name("style.css")


def normalize_money(raw):
    raw = raw.strip().removeprefix("$").replace(",", "")
    if not raw:
        return ""
    try:
        number = Decimal(raw)
        if not number.is_finite() or number < 0 or number > 2_000_000:
            raise InvalidOperation
        rounded = number.quantize(Decimal("0.01"))
    except InvalidOperation:
        raise store.InputError("Enter a valid non-negative amount in dollars.") from None
    return format(rounded, "f")


def normalize_date(raw):
    if raw:
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError:
            raise store.InputError("Use a valid date for the deadline or verification.") from None
    return ""


def normalize_record(key, form):
    values = {}
    for name, _, kind in MODULES[key]["fields"] + [("status", "Status", "text"), ("source", "Source", "text"), ("verified", "Verified", "date")]:
        value = form.get(name, "").strip()
        if kind == "money":
            value = normalize_money(value)
        elif kind == "date":
            value = normalize_date(value)
        else:
            value = value[:8000 if kind == "area" else 1500]
        if value:
            values[name] = value
    if not values.get("title"):
        raise store.InputError("Enter a title for this record.")
    if values.get("source") and not views.url(values["source"]):
        raise store.InputError("Use an http or https link for the source.")
    if values.get("status") not in STATUSES:
        values["status"] = STATUSES[0]
    return values


def normalize_profile(form):
    data = {name: form.get(name, "").strip()[:size] for name, size in (
        ("name", 80), ("state", 80), ("entry", 100), ("interests", 8000), ("credentials", 8000), ("supports", 8000), ("source", 8000),
    )}
    if not data["name"]:
        raise store.InputError("Enter the student’s name.")
    if form.get("stage") not in STAGES or form.get("housing") not in HOUSING:
        raise store.InputError("Choose a valid planning stage and housing preference.")
    return data | {"stage": form["stage"], "housing": form["housing"], "budget": normalize_money(form.get("budget", "")), "loan_free": "loan_free" in form}


def parse_questionnaire_import(text, role):
    try:
        data = json.loads(text)
        if data.get("format") != "harsha-college-intake" or data.get("version") != 1:
            raise ValueError
        responses = data.get("responses", {}).get(role, [])
        if not isinstance(responses, list):
            raise ValueError
        allowed = {key for _, key, _, _ in views.questions_for(role)}
        answers = {item["id"]: item["answer"].strip()[:8000] for item in responses
                   if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"] in allowed and isinstance(item.get("answer"), str) and item["answer"].strip()}
    except (AttributeError, ValueError, TypeError):
        raise store.InputError("Paste a response file exported from the original questionnaire.") from None
    if not answers:
        raise store.InputError(f"There are no {role} answers in that response file.")
    return answers


def report_snapshot(profile, submitted):
    f = profile["fields"]
    stored = [(label, f.get(key)) for key, label in (("stage", "Current stage"), ("entry", "College entry"),
        ("housing", "Housing"), ("interests", "Interests"), ("credentials", "Credentials"), ("supports", "Learning and campus support")) if f.get(key)]
    if f.get("budget"):
        stored.append(("Annual ceiling", views.money(f["budget"]) + (" with no borrowing" if f.get("loan_free") else "")))
    for role, submission in submitted.items():
        for key, answer in submission["answers"].items():
            if key in PROFILE_FACTS[role]:
                stored.append((f"{role.title()} · {PROFILE_FACTS[role][key]}", answer))
    priorities = [task for _, task in STAGE_FOCUS[f.get("stage", STAGES[1])]]
    return {"facts": stored, "priorities": priorities}


class LocalApp(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port):
        self.csrf_key = store.initialize().encode()
        self.stop_token = ""
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: LocalApp

    def log_message(self, *_):
        # Request URLs may contain private workspace information.
        pass

    def setup_request(self):
        port = self.server.server_port
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in self.hosts:
            self.send_error(HTTPStatus.FORBIDDEN)
            return False
        request = urlsplit(self.path)
        self.path_only = request.path
        self.query = {key: values[-1] for key, values in parse_qs(request.query).items()}
        self.cookies_to_set = []
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except Exception:
            jar = SimpleCookie()
        self.session = jar[SESSION_COOKIE].value if SESSION_COOKIE in jar else ""
        guest = jar[GUEST_COOKIE].value if GUEST_COOKIE in jar else ""
        if not guest:
            guest = secrets.token_urlsafe(24)
            self.cookie(GUEST_COOKIE, guest, store.SESSION_AGE)
        with store.database() as conn:
            self.account = store.current_account(conn, self.session)
            self.profile = store.get_profile(conn, self.account["profile_id"]) if self.account else None
        self.csrf = hmac.new(self.server.csrf_key, (self.session if self.account else guest).encode(), hashlib.sha256).hexdigest()
        return True

    def cookie(self, name, value, age):
        self.cookies_to_set.append(f"{name}={value}; Max-Age={age}; Path=/; HttpOnly; SameSite=Strict")

    def headers_for(self, status, content_type=None, *, legacy=False):
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        # A same-origin form needs a non-opaque Origin for the POST check.
        self.send_header("Referrer-Policy", "same-origin")
        script = "script-src 'unsafe-inline'; " if legacy else ""
        self.send_header("Content-Security-Policy", f"default-src 'none'; style-src 'self' 'unsafe-inline'; frame-src 'self'; {script}form-action 'self'; base-uri 'none'; frame-ancestors {'self' if legacy else 'none'}")
        for cookie in self.cookies_to_set:
            self.send_header("Set-Cookie", cookie)

    def output(self, body, status=200, content_type="text/html; charset=utf-8", *, filename=None, legacy=False):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.headers_for(status, content_type, legacy=legacy)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def redirect(self, target, message=None):
        if message:
            target += ("&" if "?" in target else "?") + urlencode({"notice": message})
        self.headers_for(303)
        self.send_header("Location", target)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def page(self, title, body, *, status=200, error=None, active=None):
        self.output(views.shell(title, body, self.csrf, account=self.account, profile=self.profile,
                                active=active or self.path_only, message=error or self.query.get("notice", ""), error=bool(error)), status)

    def missing(self):
        return self.page("Page unavailable", views.heading("Page unavailable", "This page or record is unavailable in the current workspace.", views.link("/", "Back to overview", "button")), status=404)

    def read_form(self):
        origin = self.headers.get("Origin")
        if self.headers.get("Sec-Fetch-Site") == "cross-site" or (origin and origin != "http://" + self.headers.get("Host", "")):
            raise store.InputError("Open the application locally before submitting this form.")
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            raise store.InputError("This form format is unsupported.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_FORM:
                raise ValueError
            data = self.rfile.read(size).decode("utf-8")
            form = {key: values[-1] for key, values in parse_qs(data, keep_blank_values=True, max_num_fields=80).items()}
        except (ValueError, UnicodeError):
            raise store.InputError("The form could not be read or is too large.") from None
        if not hmac.compare_digest(form.get("csrf", "").encode(), self.csrf.encode()):
            raise store.InputError("Your session changed. Reopen the form and try again.")
        return form

    def do_GET(self):
        if not self.setup_request():
            return
        if self.path_only == "/health":
            return self.output("college-journey", content_type="text/plain; charset=utf-8")
        if self.path_only == "/style.css":
            return self.output(STYLE.read_bytes(), content_type="text/css; charset=utf-8")
        if not self.account:
            if self.path_only == "/signup":
                return self.page("Create account", views.signup(self.csrf, self.query.get("seed") == "harsha"))
            if self.path_only not in ("/", "/login"):
                return self.redirect("/login")
            with store.database() as conn:
                available = store.seed_available(conn)
            return self.page("Sign in", views.login(self.csrf, available))
        return self.signed_in_get()

    def signed_in_get(self):
        path = self.path_only
        number = self.account["profile_id"]
        with store.database() as conn:
            submitted = store.submitted_answers(conn, number)
            if path == "/":
                return self.page("Overview", views.dashboard(self.profile, submitted, store.list_records(conn, number), role=self.account["role"]))
            if path == "/profile":
                people = conn.execute("SELECT name, role FROM accounts WHERE profile_id = ?", (number,)).fetchall()
                return self.page("Student profile", views.profile_view(self.profile, submitted, people, self.csrf, self.account))
            if path == "/questionnaire":
                answers, position = store.get_draft(conn, self.account, submitted)
                try:
                    position = int(self.query.get("step", position))
                except ValueError:
                    position = 0
                position = max(0, min(position, len(views.questions_for(self.account["role"]))))
                return self.page("Questionnaire", views.questionnaire_view(self.account["role"], answers, position, self.csrf))
            if path == "/questionnaire/import":
                return self.page("Import questionnaire", views.questionnaire_import(self.csrf), active="/questionnaire")
            if path.startswith("/modules/"):
                return self.get_module(conn, submitted, path.split("/")[2:])
            if path == "/reports":
                reports = conn.execute("SELECT * FROM reports WHERE profile_id = ? ORDER BY id DESC", (number,)).fetchall()
                query = self.query.get("q", "").strip()[:160]
                return self.page("Guidance library", views.reports_view(self.profile, reports, self.csrf, query))
            if path.startswith("/reports/"):
                report = conn.execute("SELECT * FROM reports WHERE id = ? AND profile_id = ?", (path.rsplit("/", 1)[-1], number)).fetchone()
                if report:
                    decoded = dict(report) | {"body": store.decode(report["body"])}
                    return self.page(report["title"], views.report_view(decoded, self.profile["revision"]), active="/reports")
                return self.missing()
            if path == "/export":
                rows = store.list_records(conn, number, include_archived=True)
                reports = [dict(row) | {"body": store.decode(row["body"])} for row in conn.execute("SELECT * FROM reports WHERE profile_id = ?", (number,))]
                export = {"format": "college-journey-profile", "version": 1, "exported": store.stamp(), "profile": self.profile,
                          "submissions": submitted, "records": rows, "reports": reports}
                return self.output(json.dumps(export, indent=2, ensure_ascii=False), content_type="application/json; charset=utf-8", filename="college-journey-profile.json")
        if path.startswith(("/library/", "/library-file/")):
            return self.get_legacy(path)
        if path in ("/login", "/signup"):
            return self.redirect("/")
        return self.missing()

    def get_module(self, conn, submitted, parts):
        key = parts[0]
        if key not in MODULES:
            return self.missing()
        active = f"/modules/{key}"
        if len(parts) == 1:
            show_archived = self.query.get("archived") == "1"
            items = store.list_records(conn, self.account["profile_id"], key, include_archived=show_archived)
            return self.page(MODULES[key]["name"], views.module_view(key, self.profile, submitted, items, self.csrf, show_archived))
        if len(parts) == 2 and parts[1] == "new":
            return self.page("Add record", views.record_view(key, None, self.csrf), active=active)
        if len(parts) == 2 and parts[1].isdecimal():
            row = conn.execute("SELECT * FROM records WHERE id = ? AND profile_id = ? AND module = ?", (parts[1], self.account["profile_id"], key)).fetchone()
            if row:
                item = dict(row) | {"fields": store.decode(row["fields"])}
                return self.page(item["fields"]["title"], views.record_view(key, item, self.csrf), active=active)
        return self.missing()

    def get_legacy(self, path):
        if not self.profile["seed"]:
            return self.missing()
        target = path.rsplit("/", 1)[-1]
        if path.startswith("/library/"):
            report = REPORT_FILES.get(target)
            if report and (ROOT / report[1]).is_file():
                frame = f'<iframe class="report-frame" title="{views.e(report[0])}" sandbox src="/library-file/{views.e(report[1])}"></iframe>'
                return self.page(report[0], views.heading(report[0], "Saved planning material", views.link("/reports", "Back to library", "button secondary")) + frame, active="/reports")
        else:
            approved = {filename for _, filename in REPORT_FILES.values()}
            if target in approved and (ROOT / target).is_file():
                return self.output((ROOT / target).read_bytes(), legacy=True)
        return self.missing()

    def do_POST(self):
        if not self.setup_request():
            return
        path = self.path_only
        if path == "/_stop":
            expected = "Bearer " + self.server.stop_token
            provided = self.headers.get("Authorization", "")
            if not self.server.stop_token or not hmac.compare_digest(expected.encode(), provided.encode()):
                return self.output("Forbidden", status=403, content_type="text/plain; charset=utf-8")
            self.output("College Journey is stopping.", content_type="text/plain; charset=utf-8")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        try:
            form = self.read_form()
            if not self.account:
                return self.account_post(path, form)
            return self.signed_in_post(path, form)
        except store.InputError as exc:
            return self.page("Check the form", views.heading("Check the form", "Review the details and return to the previous page.", views.link(self.safe_return(path), "Go back", "button secondary")), status=400, error=str(exc))

    def safe_return(self, path):
        if path.startswith("/modules/"):
            key = path.split("/")[2]
            if key in MODULES:
                return f"/modules/{key}"
        if path.startswith("/questionnaire"):
            return "/questionnaire"
        return "/profile" if self.account else "/login"

    def account_post(self, path, form):
        if path == "/signup":
            try:
                token = store.create_account(form)
            except store.InputError as exc:
                return self.page("Create account", views.signup(self.csrf, form.get("seed") == "harsha", form), status=400, error=str(exc))
        elif path == "/login":
            token = store.authenticate(form.get("username", ""), form.get("password", ""))
            if not token:
                with store.database() as conn:
                    available = store.seed_available(conn)
                return self.page("Sign in", views.login(self.csrf, available), status=401, error="The username or password did not match.")
        else:
            return self.redirect("/login")
        self.cookie(SESSION_COOKIE, token, store.SESSION_AGE)
        return self.redirect("/")

    def signed_in_post(self, path, form):
        number = self.account["profile_id"]
        if path == "/logout":
            with store.database(write=True) as conn:
                conn.execute("DELETE FROM sessions WHERE token = ?", (store.digest(self.session),))
            self.cookie(SESSION_COOKIE, "", 0)
            return self.redirect("/login")
        if path == "/profile":
            updated = normalize_profile(form)
            with store.database(write=True) as conn:
                current = store.get_profile(conn, number)
                if updated != current["fields"]:
                    conn.execute("UPDATE profiles SET fields = ? WHERE id = ?", (store.encode(updated), number))
                    store.version_profile(conn, number)
            return self.redirect("/profile", "Profile saved.")
        if path == "/invite":
            partner = "student" if self.account["role"] == "parent" else "parent"
            code = store.invite_code()
            with store.database(write=True) as conn:
                if conn.execute("SELECT id FROM accounts WHERE profile_id = ? AND role = ?", (number, partner)).fetchone():
                    raise store.InputError("That family role already has an account.")
                conn.execute("DELETE FROM invites WHERE profile_id = ? AND role = ?", (number, partner))
                conn.execute("INSERT INTO invites VALUES (?, ?, ?, ?)", (store.digest(code), number, partner, int(time.time()) + 86400))
            detail = f'<section class="panel narrow"><p>Share this code with the {partner}. They can create an account from the sign-in screen in a separate browser profile, or after you sign out.</p><p class="invite-code"><code>{views.e(code)}</code></p><p>The code can be used once and expires in 24 hours.</p></section>'
            return self.page("Family invitation", views.heading("Family invitation", "Join the same student profile.", views.link("/profile", "Back to profile", "button secondary")) + detail)
        if path.startswith("/questionnaire"):
            return self.post_questionnaire(path, form)
        if path.startswith("/modules/"):
            return self.post_module(path.split("/")[2:], form)
        if path == "/reports":
            with store.database(write=True) as conn:
                current = store.get_profile(conn, number)
                submitted = store.submitted_answers(conn, number)
                snapshot = report_snapshot(current, submitted)
                title = f"{current['fields']['name']}’s guidance · {date.today().isoformat()}"
                record_id = conn.execute("INSERT INTO reports(profile_id, profile_revision, title, body, created) VALUES (?, ?, ?, ?, ?)",
                                         (number, current["revision"], title, store.encode(snapshot), store.stamp())).lastrowid
            return self.redirect(f"/reports/{record_id}", "Guidance saved to the library.")
        return self.missing()

    def post_questionnaire(self, path, form):
        role = self.account["role"]
        questions = views.questions_for(role)
        if path == "/questionnaire/submit":
            with store.database(write=True) as conn:
                store.submit_draft(conn, self.account)
            return self.redirect("/profile", "Questionnaire submitted. Guidance now uses the updated profile.")
        if path == "/questionnaire/import":
            incoming = parse_questionnaire_import(form.get("payload", ""), role)
            with store.database(write=True) as conn:
                answers, previous = store.get_draft(conn, self.account)
                added = {key: value for key, value in incoming.items() if key not in answers}
                store.save_draft(conn, self.account, answers | added, previous)
            return self.redirect("/questionnaire", f"Imported {len(added)} answer(s) into empty draft fields.")
        if path != "/questionnaire":
            return self.missing()
        with store.database(write=True) as conn:
            answers, _ = store.get_draft(conn, self.account)
            try:
                position = int(form["step"])
                if not 0 <= position < len(questions):
                    raise ValueError
            except (ValueError, KeyError):
                raise store.InputError("Choose a valid questionnaire question.") from None
            _, key, _, _ = questions[position]
            option = form.get("choice", "")
            if option not in ANSWER_OPTIONS[role].get(key, ()):
                option = ""
            answer = "\n".join(part for part in (option, form.get("answer", "").strip()) if part)[:8000]
            direction = form.get("direction")
            if direction == "skip" or not answer:
                answers.pop(key, None)
            else:
                answers[key] = answer
            next_step = max(0, position - 1) if direction == "back" else (position if direction == "pause" else position + 1)
            store.save_draft(conn, self.account, answers, next_step)
        if direction == "pause":
            return self.redirect("/", "Questionnaire draft saved.")
        return self.redirect("/questionnaire")

    def post_module(self, parts, form):
        key = parts[0]
        if key not in MODULES or len(parts) not in (2, 3):
            return self.missing()
        number = self.account["profile_id"]
        base = f"/modules/{key}"
        item = parts[1]
        if len(parts) == 2 and item == "checklist":
            with store.database(write=True) as conn:
                old = {row["fields"]["title"] for row in store.list_records(conn, number, key, include_archived=True)}
                new = [task for task in CHECKLISTS[key] if task not in old]
                for task in new:
                    store.add_record(conn, number, key, {"title": task, "status": "To explore"})
            return self.redirect(base, f"Added {len(new)} checklist item(s).")
        if len(parts) == 3 and item.isdecimal() and parts[2] == "archive":
            with store.database(write=True) as conn:
                changes = conn.execute("UPDATE records SET archived = 1 - archived, updated = ? WHERE id = ? AND profile_id = ? AND module = ?",
                                       (store.stamp(), item, number, key)).rowcount
            if not changes:
                return self.missing()
            return self.redirect(base, "Record status updated.")
        if len(parts) != 2 or not (item == "new" or item.isdecimal()):
            return self.missing()
        try:
            data = normalize_record(key, form)
        except store.InputError as exc:
            draft = {"id": item if item.isdecimal() else None, "fields": form, "archived": False}
            return self.page("Check record", views.record_view(key, draft, self.csrf, str(exc)), status=400, active=base)
        with store.database(write=True) as conn:
            record_id = store.add_record(conn, number, key, data, int(item) if item.isdecimal() else None)
        return self.redirect(base + "/" + str(record_id), "Record saved.")

