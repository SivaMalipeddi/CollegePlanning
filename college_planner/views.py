"""HTML views for the local application."""

from datetime import date, timedelta
from decimal import Decimal
from html import escape
from urllib.parse import urlencode, urlsplit

from .content import ANSWER_OPTIONS, CHECKLISTS, GUIDES, HOUSING, MODULES, PROFILE_FACTS, QUESTIONS, REPORT_FILES, SOURCES, STAGES, STAGE_FOCUS, STATUSES, search_guides


def e(value):
    return escape(str(value if value is not None else ""), quote=True)


def url(value):
    try:
        parts = urlsplit(value or "")
    except ValueError:
        return ""
    return e(value) if parts.scheme in ("https", "http") and parts.netloc else ""


def money(value):
    amount = Decimal(value)
    return f"${amount:,.0f}" if amount == amount.to_integral_value() else f"${amount:,.2f}"


def annual_cost(fields):
    if not fields.get("cost") or not fields.get("grants"):
        return None
    return max(Decimal(0), Decimal(fields["cost"]) - Decimal(fields["grants"]))


def field(name, label, value="", kind="text", *, required=False, options=()):
    label_id = f"field-{name}"
    req = " required" if required else ""
    if options:
        choices = "".join(f'<option value="{e(option)}"{" selected" if option == value else ""}>{e(option)}</option>' for option in options)
        control = f'<select id="{label_id}" name="{name}"{req}>{choices}</select>'
    elif kind == "area":
        control = f'<textarea id="{label_id}" name="{name}" rows="4" maxlength="8000"{req}>{e(value)}</textarea>'
    else:
        extra = ' inputmode="decimal" placeholder="0.00"' if kind == "money" else ""
        native = kind if kind in ("date", "password", "url") else "text"
        control = f'<input id="{label_id}" name="{name}" type="{native}" value="{e(value)}" maxlength="1500"{extra}{req}>'
    return f'<label class="field" for="{label_id}"><span>{e(label)}</span>{control}</label>'


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{e(value)}">'


def form(action, csrf, body, *, style=""):
    return f'<form method="post" action="{action}" class="{style}">{hidden("csrf", csrf)}{body}</form>'


def button(label, *, name="", value="", style=""):
    arg = f' name="{e(name)}" value="{e(value)}"' if name else ""
    return f'<button type="submit" class="button {style}"{arg}>{e(label)}</button>'


def link(path, label, style=""):
    return f'<a class="{style}" href="{e(path)}">{e(label)}</a>'


def sources(keys):
    return source_links([SOURCES[key] for key in keys])


def source_links(items):
    links = [f'<a href="{url(destination)}" target="_blank" rel="noopener noreferrer">{e(label)}</a>' for label, destination in items if url(destination)]
    return f'<div class="sources">{"".join(links)}</div>' if links else ""


def heading(title, description, actions="", eyebrow="Student workspace"):
    return f'<header class="heading"><div><p class="eyebrow">{e(eyebrow)}</p><h1>{e(title)}</h1><p>{e(description)}</p></div>{actions}</header>'


def note(message, error=False):
    return f'<div class="notice{" error" if error else ""}" role="{"alert" if error else "status"}">{e(message)}</div>' if message else ""


def shell(title, content, csrf, *, account=None, profile=None, active="", message="", error=False):
    def nav_item(path, label):
        current = ' aria-current="page"' if path == active else ""
        return f'<a href="{path}"{current}>{e(label)}</a>'

    if account is None:
        return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>{e(title)} · College Journey</title><link rel="stylesheet" href="/style.css"></head>
        <body class="auth"><main class="auth-shell"><div class="auth-story"><div class="brand-mark">CJ</div>
        <p class="eyebrow">Your local planning workspace</p><h1>College<br>Journey</h1>
        <p>Make the next college decision with the student’s goals, evidence and support needs in view.</p>
        <div class="auth-caption">High school · Admissions · College · Career</div></div>
        <div class="auth-panel">{note(message, error)}{content}</div></main></body></html>'''

    fields = profile["fields"]
    primary = [("/", "Overview"), ("/profile", "Student profile"), ("/questionnaire", "Questionnaire"), ("/reports", "Guidance library")]
    navigation = '<nav aria-label="Main navigation">' + ''.join(nav_item(*item) for item in primary) + '</nav>'
    groups = {}
    for key, module in MODULES.items():
        groups.setdefault(module["group"], []).append((f"/modules/{key}", module["name"]))
    for group, items in groups.items():
        navigation += f'<nav aria-label="{e(group)}"><p>{e(group)}</p>{"".join(nav_item(*item) for item in items)}</nav>'
    top = form("/logout", csrf, button("Sign out", style="quiet"), style="inline")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{e(title)} · College Journey</title><link rel="stylesheet" href="/style.css"></head>
    <body><a class="skip" href="#main">Skip to content</a><div class="app">
    <aside class="sidebar"><a class="brand" href="/"><span class="brand-mark">CJ</span><span>College Journey<small>Local workspace</small></span></a>
    <details class="nav-drawer" open><summary>Menu</summary>{navigation}</details></aside>
    <div class="workspace"><div class="topbar"><div><strong>{e(fields.get('name'))}</strong><span>{e(fields.get('stage'))}</span></div>
    <div><span>{e(account['name'])} · {e(account['role'].title())}</span>{top}</div></div>
    <main id="main">{note(message, error)}{content}</main></div></div></body></html>'''


def login(csrf, seed_available):
    inputs = field("username", "Username", required=True) + field("password", "Password", kind="password", required=True)
    return '<h2>Sign in</h2><p>Use your parent or student account.</p>' + form("/login", csrf, inputs + button("Sign in")) + '<div class="auth-links">' + link("/signup", "Create a local account") + (link("/signup?seed=harsha", "Set up Harsha’s workspace") if seed_available else "") + '</div>'


def signup(csrf, seeded=False, values=None):
    values = values or {}
    inputs = (field("name", "Your display name", values.get("name", ""), required=True)
              + field("username", "Choose a username", values.get("username", ""), required=True)
              + field("password", "Password (at least 10 characters)", kind="password", required=True))
    if seeded:
        inputs += hidden("seed", "harsha") + '<p class="muted">Harsha’s initial profile will include the verified school and ACT information and the family interview notes.</p>'
    else:
        inputs += field("invite", "Family invitation code (if joining)", values.get("invite", ""))
        inputs += field("student_name", "Student name (for a new profile)", values.get("student_name", ""))
    inputs += field("role", "Your role for a new profile", values.get("role", "parent"), options=("parent", "student"))
    return f'<h2>{"Set up Harsha’s workspace" if seeded else "Create a local account"}</h2>' + form("/signup", csrf, inputs + button("Create account")) + '<div class="auth-links">' + link("/login", "Back to sign in") + '</div>'


def dashboard(profile, submissions, records, *, role="parent", today=None):
    today = today or date.today()
    f = profile["fields"]
    stage = f.get("stage", STAGES[1])
    focus = STAGE_FOCUS.get(stage, STAGE_FOCUS[STAGES[1]])
    cap = money(f["budget"]) if f.get("budget") else "Set a budget"
    completed = sum(item["fields"].get("status") == "Done" for item in records)
    parent_count = len(submissions.get("parent", {}).get("answers", {}))
    student_count = len(submissions.get("student", {}).get("answers", {}))
    due = sorted((item for item in records if item["fields"].get("due") and item["fields"].get("status") != "Done"), key=lambda item: item["fields"]["due"])
    soon = [item for item in due if item["fields"]["due"] <= (today + timedelta(days=14)).isoformat()]
    quarter = [item for item in due if (today + timedelta(days=14)).isoformat() < item["fields"]["due"] <= (today + timedelta(days=90)).isoformat()]
    focus_keys = {key for key, _ in focus}
    undated = [item for item in reversed(records) if item["module"] in focus_keys and not item["fields"].get("due") and item["fields"].get("status") != "Done"][:3]

    def focus_list(items):
        return ''.join(f'<li>{link("/modules/" + key if key in MODULES else "/profile", description)}</li>' for key, description in items)

    def deadline_list(items):
        return ''.join(f'<li>{link("/modules/" + item["module"] + "/" + str(item["id"]), item["fields"]["title"])} <span class="muted">{e(item["fields"].get("due", ""))}</span></li>' for item in items[:5])

    immediate = focus_list(focus[:1])
    if not student_count:
        next_survey = link("/questionnaire", "Continue your questionnaire") if role == "student" else link("/profile", "Review the status of the student’s questionnaire")
        immediate = f'<li>{next_survey}</li>' + immediate
    priorities = ''.join(f'<a class="module-tile" href="/modules/{key}"><small>{e(module["group"])}</small><strong>{e(module["name"])}</strong><span>{e(module["intro"])}</span></a>' for key, module in MODULES.items())
    tags = f'<span class="tag">{e(f.get("housing", "Undecided"))}</span>'
    if f.get("loan_free"):
        tags += '<span class="tag">Loan-free goal</span>'
    return heading(f"{f['name']}’s college journey", "See what needs attention now and where to go next.") + f'''
    <div class="metrics"><div><small>Planning stage</small><strong>{e(stage)}</strong><span>{e(f.get('entry', 'Entry year to confirm'))}</span></div>
    <div><small>Annual family ceiling</small><strong>{e(cap)}</strong>{tags}</div>
    <div><small>Profile questionnaire answers</small><strong>{parent_count + student_count}</strong><span>{parent_count} parent · {student_count} student</span></div>
    <div><small>Tracked milestones complete</small><strong>{completed} of {len(records)}</strong><span>Across all modules</span></div></div>
    <div class="grid2"><section class="panel focus"><p class="eyebrow">Next 14 days</p><h2>Focus now</h2><ul class="task-list">{deadline_list(soon)}{immediate}</ul></section>
    <section class="panel"><p class="eyebrow">Next 90 days</p><h2>This quarter</h2><ul class="task-list">{deadline_list(quarter)}{deadline_list(undated)}{focus_list(focus[1:])}</ul></section></div>
    <h2 class="section-title">Explore your journey</h2><div class="module-grid">{priorities}</div>'''


def profile_view(profile, submissions, accounts, csrf, account):
    f = profile["fields"]
    identity = (field("name", "Student name", f.get("name"), required=True)
                + field("stage", "Current stage", f.get("stage"), options=STAGES)
                + field("state", "State or tuition residence to verify", f.get("state"))
                + field("entry", "College entry term", f.get("entry"))
                + field("housing", "Housing preference", f.get("housing"), options=HOUSING)
                + field("budget", "Annual family budget (USD)", f.get("budget"), "money")
                + f'<label class="check"><input name="loan_free" type="checkbox"{" checked" if f.get("loan_free") else ""}> Plan for no student or parent borrowing</label>')
    details = ''.join(field(key, label, f.get(key), "area") for key, label in (
        ("interests", "Interests and activities"), ("credentials", "Credentials and testing"), ("supports", "Learning and campus support"), ("source", "Where these details came from"),
    ))
    responses = ""
    for role in QUESTIONS:
        submission = submissions.get(role, {})
        answer_rows = ''.join(f'<dt>{e(PROFILE_FACTS[role][key])}</dt><dd>{e(answer)}</dd>' for key, answer in submission.get("answers", {}).items() if key in PROFILE_FACTS[role])
        fallback = '<p class="muted">Awaiting a submitted questionnaire.</p>'
        credit = f'<p class="small">{e(submission.get("name") or "Family interview notes")} · {e(submission.get("created", "")[:10])}</p>' if submission else ""
        responses += f'<section class="panel"><h3>{e(role.title())} perspective</h3>{credit}{("<dl>" + answer_rows + "</dl>") if answer_rows else fallback}</section>'
    names = ''.join(f'<li>{e(person["name"])} · {e(person["role"].title())}</li>' for person in accounts)
    invite = form("/invite", csrf, button("Create family invitation", style="secondary")) if len(accounts) < 2 else '<p>Both family roles are linked.</p>'
    return heading("Student profile", "The shared profile powers planning and recommendations. A submitted questionnaire keeps its author and date.", eyebrow=f"Profile version {profile['revision']}") + f'''
    <div class="grid2">{responses}</div><section class="panel"><h2>Profile settings and evidence</h2>
    {form("/profile", csrf, '<div class="field-grid">' + identity + '</div>' + details + button("Save profile"))}</section>
    <section class="panel"><h2>Family accounts</h2><ul>{names}</ul><p class="muted">Connect the other family member with a one-time code. This gives them access to the shared profile and their own questionnaire.</p>{invite}</section>'''


def questions_for(role):
    return [(section["title"], *question) for section in QUESTIONS[role] for question in section["questions"]]


def questionnaire_view(role, answers, position, csrf):
    questions = questions_for(role)
    count = len(questions)
    progress = f'<div class="progress-line"><progress value="{len(answers)}" max="{count}"></progress><span>{len(answers)} of {count} answered</span></div>'
    top = heading(f"{role.title()} questionnaire", "One question at a time. Drafts are private to your account until you update the shared profile.", eyebrow="Profile interview")
    if position >= count:
        rows = ''.join(f'<li><div><strong>{e(prompt)}</strong><p>{e(answers.get(key) or "Skipped")}</p></div>{link("/questionnaire?step=" + str(index), "Edit", "button quiet")}</li>'
                       for index, (_, key, prompt, _) in enumerate(questions))
        return top + f'<section class="panel question"><h2>Review your answers</h2>{progress}<ul class="review-list">{rows}</ul>{form("/questionnaire/submit", csrf, button("Update shared profile"))}</section>'

    section, key, prompt, hint = questions[position]
    options = ANSWER_OPTIONS[role].get(key, ())
    stored = answers.get(key, "")
    prefix, _, details = stored.partition("\n")
    selected = prefix if prefix in options else ""
    option_markup = "".join(f'<label class="choice"><input name="choice" type="radio" value="{e(option)}"{" checked" if option == selected else ""}>{e(option)}</label>' for option in options)
    picker = f'<fieldset class="choices"><legend>Choose an answer if it fits</legend>{option_markup}<label class="choice"><input name="choice" type="radio" value="">Use my own words</label></fieldset>' if options else ""
    area = field("answer", "Your example or answer", details if selected else stored, "area")
    actions = button("Save and continue", name="direction", value="next") + button("Skip this question", name="direction", value="skip", style="secondary")
    if position:
        actions = button("Back", name="direction", value="back", style="quiet") + actions
    actions += button("Save and pause", name="direction", value="pause", style="quiet")
    body = hidden("step", position) + picker + area + f'<div class="actions">{actions}</div>'
    return top + f'<section class="panel question">{progress}<p class="eyebrow">{e(section)} · Question {position + 1} of {count}</p><h2>{e(prompt)}</h2><p class="muted">{e(hint)}</p>{form("/questionnaire", csrf, body)}<div class="question-footer">{link("/questionnaire?step=" + str(count), "Review answers")}{link("/questionnaire/import", "Import previous questionnaire")}</div></section>'


def questionnaire_import(csrf):
    return heading("Import previous answers", "Paste the contents of your downloaded questionnaire JSON. Answers already saved for your role stay in place.") + '<section class="panel narrow">' + form("/questionnaire/import", csrf, field("payload", "Questionnaire JSON", kind="area", required=True) + button("Import into my draft")) + '</section>'


def recommendations(key, profile, submitted):
    f = profile["fields"]
    parent = submitted.get("parent", {}).get("answers", {})
    student = submitted.get("student", {}).get("answers", {})
    result = []
    if key in ("junior", "courses", "colleges", "career"):
        interest = student.get("repeat") or student.get("free") or f.get("interests")
        if interest:
            result.append(("Explore the student’s interests", interest, "Student questionnaire" if student.get("repeat") or student.get("free") else "Profile interests"))
    if key in ("junior", "courses", "colleges", "transition", "degree"):
        technique = student.get("new") or parent.get("supports")
        if technique:
            result.append(("Plan how the student can get started", technique, "Student questionnaire" if student.get("new") else "Parent questionnaire"))
        if key == "transition" and student.get("routine"):
            result.append(("Practice dorm routines", student["routine"], "Student questionnaire"))
    if key in ("colleges", "transition", "aid") and f.get("housing") not in (None, "Undecided"):
        result.append(("Use the student’s housing preference", f["housing"], "Profile settings"))
    if key in ("colleges", "aid", "scholarships") and f.get("budget"):
        result.append(("Check every year against the ceiling", money(f["budget"]) + (" per year, with no borrowing" if f.get("loan_free") else " per year"), "Profile settings"))
    if key == "applications" and f.get("entry"):
        result.append(("Verify the right application cycle", f["entry"], "Profile settings"))
    return result


def comparison_view(key, profile, records):
    active = [row for row in records if not row["archived"]]
    rows = []
    if key == "colleges":
        active = [row for row in active if any(row["fields"].get(name) for name in ("program", "housing", "support", "career"))]
        if len(active) < 2:
            return ""
        headers = ("College", "Program and cycle", "Housing", "Support", "Career opportunities")
        for row in active:
            f = row["fields"]
            rows.append((link(f'/modules/colleges/{row["id"]}', f["title"]),
                         ' · '.join(e(f[name]) for name in ("program", "cycle") if f.get(name)) or "To verify",
                         *(e(f.get(name) or "To verify") for name in ("housing", "support", "career"))))
        title = "Compare college research"
    elif key == "aid":
        headers = ("College scenario", "Academic year", "Evidence", "Net cost", "Annual budget check")
        cap = profile["fields"].get("budget")
        for row in active:
            f = row["fields"]
            amount = annual_cost(f)
            if amount is None:
                continue
            difference = amount - Decimal(cap) if cap else None
            check = "Budget not set" if difference is None else (f"{money(difference)} over" if difference > 0 else "Within ceiling")
            rows.append((link(f'/modules/aid/{row["id"]}', f["title"]), e(f.get("term") or "To verify"),
                         e(f.get("basis") or "To verify"), e(money(amount)), e(check)))
        title = "Compare costs by academic year"
    if not rows:
        return ""
    columns = ''.join(f'<th scope="col">{e(column)}</th>' for column in headers)
    cells = ''.join(f'<tr><th scope="row">{row[0]}</th>{"".join(f"<td>{value}</td>" for value in row[1:])}</tr>' for row in rows)
    return f'<section class="panel"><h2>{title}</h2><div class="scroll-table" tabindex="0" role="region" aria-label="{title}"><table><thead><tr>{columns}</tr></thead><tbody>{cells}</tbody></table></div></section>'


def module_view(key, profile, submitted, records, csrf, show_archived=False):
    module = MODULES[key]
    base = f"/modules/{key}"
    recap = ''.join(f'<li><strong>{e(task)}</strong><p class="pre-wrap">{e(evidence)}</p><small>{e(origin)}</small></li>' for task, evidence, origin in recommendations(key, profile, submitted))
    next_steps = ''.join(f'<li>{e(task)}</li>' for task in CHECKLISTS[key])
    if records:
        cards = ""
        for record in records:
            data = record["fields"]
            amount = annual_cost(data) if key == "aid" else None
            cost = ""
            if key == "aid":
                cap = profile["fields"].get("budget")
                if amount is None:
                    cost = '<p class="muted">Enter cost and grants to calculate the net price.</p>'
                else:
                    outcome = "Budget not set" if not cap else ("Within annual ceiling" if amount <= Decimal(cap) else f"{money(amount - Decimal(cap))} over the ceiling")
                    cost = f'<p><strong>{e(money(amount))}</strong> net cost · {e(outcome)}</p>'
            facts = [data.get(key, "") for key in ("due", "program", "term", "cycle", "sponsor", "school", "contact") if data.get(key)]
            tags = " · ".join(facts)
            cards += f'<article class="record"><div><span class="tag">{e("Archived" if record["archived"] else data.get("status"))}</span><h3>{link(base + "/" + str(record["id"]), data.get("title"))}</h3><p class="muted">{e(tags)}</p>{cost}</div>{link(base + "/" + str(record["id"]), "Open", "button secondary")}</article>'
    else:
        cards = '<p class="muted">No records here yet. Add one to track your own plans or use the suggested checklist.</p>'
    return heading(module["name"], module["intro"], link(base + "/new", "Add " + module["record"].lower(), "button"), eyebrow=module["group"]) + f'''
    <div class="grid2"><section class="panel"><h2>What to verify</h2><p>{e(module["guide"])}</p>{sources(module["sources"])}</section>
    <section class="panel"><h2>From this student’s profile</h2>{('<ul class="recap">'+recap+'</ul>') if recap else '<p class="muted">Add profile details or submit a questionnaire to tailor this module.</p>'}{link('/profile','Review profile')}</section></div>
    {comparison_view(key, profile, records)}<section class="panel"><div class="split"><div><h2>Your records</h2><p class="muted">Use the source field to save the official page and verification date.</p></div>{link(base + ("" if show_archived else "?archived=1"), "Active records" if show_archived else "Include archived", "button quiet")}</div>{cards}</section>
    <section class="panel"><h2>Suggested checklist</h2><ol class="task-list">{next_steps}</ol>{form(base + "/checklist", csrf, button("Add missing checklist items", style="secondary"))}</section>'''


def record_view(key, record, csrf, errors=None):
    module = MODULES[key]
    base = f"/modules/{key}"
    data = record["fields"] if record else {}
    endpoint = base + (f"/{record['id']}" if record and record.get("id") else "/new")
    inputs = ''.join(field(name, label, data.get(name, ""), kind, required=name == "title") for name, label, kind in module["fields"])
    inputs += field("status", "Status", data.get("status", STATUSES[0]), options=STATUSES)
    inputs += field("source", "Official source link", data.get("source", ""), "url")
    inputs += field("verified", "Date checked", data.get("verified", ""), "date")
    external = source_links([("Open the saved source", data.get("source", ""))])
    archive = form(endpoint + "/archive", csrf, button("Restore record" if record["archived"] else "Archive record", style="secondary")) if record and record.get("id") else ""
    return heading(("Edit " if record and record.get("id") else "Add ") + module["record"].lower(), module["intro"], link(base, "Back to " + module["name"], "button secondary")) + f'<section class="panel narrow">{note(errors, True)}{external}{form(endpoint, csrf, inputs + button("Save record"))}<div class="question-footer">{archive}</div></section>'


def reports_view(profile, stored, csrf, query=""):
    archive = ''.join(f'<article class="record"><div><h3>{link("/reports/" + str(row["id"]), row["title"])}</h3><p class="muted">{e(row["created"][:10])} · Profile version {row["profile_revision"]}</p></div><span class="tag">{"Current profile" if row["profile_revision"] == profile["revision"] else "Earlier profile"}</span></article>' for row in stored)
    guides = ''.join(f'<article class="panel"><h3>{e(title)}</h3><p>{e(guide)}</p>{sources(refs)}</article>' for title, guide, refs in GUIDES)
    legacy = ''.join(f'<li>{link("/library/" + key, entry[0])}</li>' for key, entry in REPORT_FILES.items()) if profile["seed"] else ""
    search = f'<form method="get" action="/reports" class="guide-search"><label class="field" for="guide-query"><span>Search local guides</span><input type="search" id="guide-query" name="q" maxlength="160" value="{e(query)}" placeholder="Try FAFSA, course credit, or internships" required></label>{button("Search")}</form>'
    if query:
        matches = ''.join(f'<article class="result"><h3>{e(title)}</h3><p>{e(guide)}</p>{sources(refs)}</article>' for title, guide, refs in search_guides(query))
        search += f'<h3>Results for {e(query)}</h3>{matches or "<p>No matching guides. Try a shorter term or browse the family guides below.</p>"}'
    return heading("Guidance library", "Find guides, read research reports, and save a snapshot of the current profile and priorities.", link("/export", "Export shared profile", "button secondary")) + f'''
    <section class="panel">{search}</section>
    <section class="panel"><h2>Saved guidance snapshots</h2><p>A snapshot keeps the profile and priorities as they were when you saved it.</p>{form("/reports", csrf, button("Save current guidance"))}{archive or '<p class="muted">No snapshots saved yet.</p>'}</section>
    {('<section class="panel"><h2>Harsha’s planning records</h2><ul>' + legacy + '</ul></section>') if legacy else ''}
    <h2 class="section-title">Family guides</h2><div class="grid2">{guides}</div>'''


def report_view(report, current_revision):
    body = report["body"]
    facts = ''.join(f'<dt>{e(name)}</dt><dd>{e(value)}</dd>' for name, value in body["facts"])
    priorities = ''.join(f'<li>{e(value)}</li>' for value in body["priorities"])
    status = "This report uses an earlier profile version. Open the current profile before acting on it." if report["profile_revision"] != current_revision else "This report uses the current profile version."
    return heading(report["title"], status, link("/reports", "Back to library", "button secondary"), eyebrow=f"Saved {report['created'][:10]}") + f'<section class="panel"><h2>Focus for this stage</h2><ul>{priorities}</ul></section><section class="panel"><h2>Profile evidence</h2><dl>{facts}</dl></section>'


