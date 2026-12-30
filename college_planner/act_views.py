"""Reading and English dashboard for the signed-in family."""

from datetime import date

from . import act
from .views import button, e, field, form, heading, hidden, link

PATH = "/act"


def stamp(day):
    return date.fromisoformat(day).strftime("%b %d, %Y") if len(day) == 10 else date.fromisoformat(day + "-01").strftime("%b %Y")


def clock(seconds):
    return "—" if seconds is None else f"{seconds//60}:{seconds%60:02}"


def fraction(a, n):
    return f"{a}/{n} · {a/n:.0%}" if n else "No results yet"


def bar(label, a, n, caption="", *, scaled=False):
    text = f"{a} / 36" if scaled else fraction(a, n)
    return f"""<div class="act-bar"><div><b>{e(label)}</b><strong>{text}</strong></div>
        <div class="act-track{' scale' if scaled else ''}" aria-hidden="true"><i style="width:{100*a/n:.2f}%"></i></div>
        <small>{e(caption)}</small></div>"""


def session_table(records, csrf, archived):
    lines = []
    for item in reversed(records):
        r = item["fields"]
        path = f"{PATH}/{item['id']}"
        context = [r["setting"]]
        if r.get("layout"):
            context.append(r["layout"])
        if r.get("help"):
            context.append("Help used")
        if r.get("repeat"):
            context.append("Repeat")
        if r.get("exposure") == "Unknown":
            context.append("Prior exposure unknown")
        if r.get("interrupted"):
            context.append("Interrupted")
        details = [f"{e(name)} {ok}/{n}" for name, (ok, n) in r["skills"].items()]
        if "evidence" in r:
            unit = "sentence" if r.get("round") == 3 else "paragraph"
            details.append(f'{r["evidence"]}/{r["total"]} correct with a suggested {unit}')
        if r.get("round") == 1:
            details.append(f'{r["without_clue"]} correct without a clue · {r["hints"]} clues opened')
        if r.get("round") in (2, 3, 4):
            details.append(f'{clock(r["read_seconds"])} reading · {r["pauses"]} pauses · {r["unsure"]} marked unsure')
            if r["round"] == 2 and not r["deferred"]:
                details.append("Feedback between sets possible")
            if r["round"] == 4:
                if r["retries"]:
                    details.append(f'{r["recovered"]}/{r["retries"]} corrected after a clue')
                if r["refresher"]:
                    details.append("Day 2 refresher " + e(r["refresher"].lower()))
        if r.get("notes"):
            details.append(e(r["notes"]))
        title = e(r["title"])
        if details:
            title = f'<details><summary>{title}</summary><div class="small">{"<br>".join(details)}</div></details>'
        controls = link(path, "Edit") if not item["source_key"] and not archived else ""
        controls += form(path + "/archive", csrf, button("Restore" if archived else "Archive", name="state",
                                                      value="0" if archived else "1", style="quiet"), style="inline")
        result = f'{r["score"]}/{r["total"]}'
        if r["scale"]:
            result += f'<br><b>{r["scale"]} / 36</b>'
        label = f'Round {r["round"]}' if r.get("round") else r["kind"]
        lines.append(f"""<tr><td>{stamp(r["day"])}<br><small>{e(label)}</small></td><td>{title}</td>
            <td>{e(" · ".join(context))}</td><td>{result}</td><td>{clock(r["seconds"])}</td><td>{controls}</td></tr>""")
    if not lines:
        return '<p class="muted">No sessions here yet.</p>'
    return f"""<div class="act-table"><table><thead><tr><th>Date</th><th>Session and skills</th>
        <th>Setting</th><th>Result</th><th>Time</th><th>Manage</th></tr></thead>
        <tbody>{''.join(lines)}</tbody></table></div>"""


def comparison(practice):
    clean = [r for r in practice if act.comparable(r)]
    blocks = []
    for setting in act.SETTINGS[:2]:
        group = [r for r in clean if r["setting"] == setting]
        if group:
            label = "session" if len(group) == 1 else "sessions"
            blocks.append(bar(setting, *act.totals(group), f"{len(group)} {label} · first answers"))
        else:
            blocks.append(f'<p><b>{setting}</b><br><span class="muted">No fresh results recorded.</span></p>')
    note = "Round 1 did not record who was present." if any(r.get("round") == 1 for r in practice) else ""
    return f"""<section class="panel"><h2>Practice settings</h2>{''.join(blocks)}
        <p class="small">Only new, unaided practice counts here. {note}
        Compare similar passages and time limits before drawing conclusions.</p></section>"""


def history(practice, subject):
    if not practice:
        return f'<p>No {subject} practice has been recorded. Log an unfamiliar set before reviewing corrections.</p>'
    charts = []
    for r in practice[-10:]:
        caption = [stamp(r["day"]), r["setting"]]
        if r.get("round"):
            caption.append(f'Round {r["round"]}')
        if r.get("round") == 1:
            caption.append(f'{r["hints"]} clues')
        elif r["help"]:
            caption.append("With help")
        if r["repeat"]:
            caption.append("Repeat")
        if r.get("layout"):
            caption.append(r["layout"])
        if r["seconds"] is not None:
            caption.append(clock(r["seconds"]))
        charts.append(bar(r["title"], r["score"], r["total"], " · ".join(caption)))
    return "".join(charts)


def round_summary(practice):
    chunks = []
    first = [r for r in practice if r.get("round") == 1]
    if first:
        n = sum(r["total"] for r in first)
        no_clue = sum(r["without_clue"] for r in first)
        matched = sum(r["evidence"] for r in first)
        chunks.append(f"<b>Round 1</b> · {no_clue}/{n} correct without opening a clue. "
                      f"{matched}/{n} correct with evidence overlapping a suggested paragraph.")
    second = [r for r in practice if r.get("round") == 2]
    if second:
        solo = [r for r in second if act.comparable(r) and r["setting"] == "Independent"]
        text = f'<b>Round 2</b> · {len(second)}/4 submitted · {len(solo)} fresh solo. '
        if len(solo) >= 2:
            marks = [r["score"] for r in solo]
            text += f"Solo range {min(marks)}–{max(marks)} out of 9. "
        if len(solo) == 4 and len({r["day"] for r in solo}) == 1 and all(r.get("same_day") for r in solo):
            for label, pair in [("First two", solo[:2]), ("Last two", solo[2:])]:
                text += f'{label} {act.totals(pair)[0]}/18 in {clock(sum(r["seconds"] for r in pair))}. '
            text += "This comparison covers one day."
        chunks.append(text)
    third = [r for r in practice if r.get("round") == 3]
    if third:
        score, total = act.totals(third)
        chunks.append(f'<b>Round 3</b> · {len(third)}/{len(act.ROUND_THREE_MODES)} reviewed · '
                      f'{score}/{total} correct on the first try.')
    fourth = [r for r in practice if r.get("round") == 4]
    if fourth:
        score, total = act.totals(fourth)
        text = (f'<b>Round 4</b> · {len(fourth)}/{len(act.ROUND_FOUR_PASSAGES)} reviewed · '
                f'{score}/{total} correct on the first try ({score/total:.0%}).')
        retries = sum(r["retries"] for r in fourth)
        if retries:
            text += f' {sum(r["recovered"] for r in fourth)}/{retries} corrected after a clue.'
        chunks.append(text)
    return "".join(f'<p class="act-summary">{x}</p>' for x in chunks)


def dashboard(profile, subject, records, csrf, archived=False):
    slug = subject.lower()
    base = PATH + "?subject=" + slug
    tabs = "".join(f'<a href="{PATH}?subject={name.lower()}"'
                   + (' aria-current="page"' if subject == name else "") + f'>{name}</a>' for name in act.SUBJECTS)
    top = heading("Reading & English", "Follow first answers, compare practice settings and choose the next exercise.",
                  link(f"{PATH}/new?subject={slug}", f"Log {subject} work", "button"), "ACT preparation")
    controls = f'<nav aria-label="ACT subject" class="act-tabs">{tabs}</nav>'
    records = [r for r in records if r["fields"]["subject"] == subject]
    records.sort(key=lambda r: (r["fields"]["day"], r["fields"].get("finished", r["fields"].get("passage", 0))))
    if archived:
        return top + controls + '<section class="panel"><h2>Archived sessions</h2>' + link(base, "Back to results") + session_table(records, csrf, True) + '</section>'
    rows = [r["fields"] for r in records]
    exams = [r for r in rows if r["kind"] == act.OFFICIAL]
    practice = [r for r in rows if r["kind"] != act.OFFICIAL]
    last = exams[-1] if exams else None
    personal = max((r["scale"] for r in exams), default="—")
    goal = "Goal 30+" if profile["seed"] else "Section score"
    latest = f'{last["scale"]} <small>of 36</small>' if last else "—"
    period = stamp(last["day"]) if last else "No official score yet"
    if profile["seed"]:
        period += " · " + ("60 min" if subject == "Reading" else "52 min 30 sec") + " at 50% extra time"
    advice = "".join(f'<p><b>{e(name)}</b> · {e(text)}</p>' for name, text in act.coaching(subject, rows))
    hero = f"""<div class="act-hero"><div><p class="eyebrow">Latest official {subject} · {goal}</p>
        <div class="act-score">{latest}</div><p>Best {personal} · {period}</p></div>
        <div><p class="eyebrow">Next practice</p>{advice}</div></div>"""
    raw = "".join(bar(stamp(r["day"]), r["scale"], 36, f'{r["score"]}/{r["total"]} scored items', scaled=True) for r in exams)
    skills = ""
    if last:
        skills = "".join(bar(name, *values) for name, values in last["skills"].items())
    if profile["seed"] and subject == "Reading":
        count = sum(r.get("round") == 2 for r in practice)
        third = sum(r.get("round") == 3 for r in practice)
        fourth = sum(r.get("round") == 4 for r in practice)
        upload = f"""<details class="panel act-import"><summary>Import a reading backup · Round 2 progress {count}/4 ·
          Round 3 progress {third}/{len(act.ROUND_THREE_MODES)} · Round 4 progress {fourth}/{len(act.ROUND_FOUR_PASSAGES)}</summary>
          <p>Select a JSON backup from <b>Save a copy</b> in Rounds 1–4. Each passage counts once.
          Rounds 3 and 4 include only reviewed passages. Keep the original for notes and reflections.</p>
          <form method="post" action="/act/import" enctype="multipart/form-data">
          {hidden("csrf", csrf)}<label class="field">Reading backup<input type="file" accept=".json,application/json" name="backup" required></label>
          {button("Import results")}</form></details>"""
    else:
        upload = ""
    practice_skills = act.skill_totals(practice)
    ranked = sorted(practice_skills.items(), key=lambda pair: pair[1][0]/pair[1][1])
    skill_rows = "".join(bar(name, *values) for name, values in ranked)
    return top + controls + hero + upload + f"""
      <div class="grid2"><section class="panel"><h2>Official scores</h2>
      {raw or '<p>Add a score from an ACT report to start the chart.</p>'}
      {'<h3>Latest category results</h3>' + skills if skills else ''}</section>{comparison(practice)}</div>
      {round_summary(practice)}
      <div class="grid2"><section class="panel"><h2>Practice history</h2>
      <p class="small">Last 10 sessions, oldest first. First answers include any help used. These percentages have no ACT conversion.</p>
      {history(practice, subject)}</section>
      <section class="panel"><h2>Practice by skill</h2><p class="small">All logged practice with skill counts, including assisted work. Select a session below for its breakdown.</p>
      {skill_rows or '<p>Add skill counts to see patterns here.</p>'}</section></div>
      <section class="panel"><div class="split"><h2>Session log</h2>{link(base+"&archived=1","View archived")}</div>
      <p class="small">Newest first · Times in minutes and seconds · Expand a session for its details.</p>
      {session_table(records, csrf, False)}</section>"""


def entry(subject, csrf, values=None, session_id=None):
    v = values or {}
    path = f"/act/{session_id}" if session_id else "/act/new"
    controls = hidden("subject", subject)
    controls += field("title", "Passage or test name", v.get("title"), required=True)
    controls += '<div class="field-grid">'
    controls += field("day", "Date", v.get("day", date.today().isoformat()), "date", required=True)
    controls += field("kind", "Result type", v.get("kind"), options=act.KINDS)
    controls += field("setting", "Practice setting", v.get("setting"), options=act.SETTINGS)
    controls += field("seconds", "Active seconds (optional)", v.get("seconds"))
    controls += field("score", "First answers correct", v.get("score"), required=True)
    controls += field("total", "Total scored questions", v.get("total"), required=True) + "</div>"
    controls += field("scale", "Section score, 1–36 (official test or scored full section only)", v.get("scale"))
    for key, text in [("help", "Received help before submitting"), ("repeat", "Previously seen material")]:
        controls += f'<label class="check"><input type="checkbox" name="{key}" {"checked" if v.get(key) else ""}>{text}</label>'
    controls += '<details class="act-import panel" open><summary>Skill breakdown (optional)</summary><p class="small">Enter correct and total for the skills you reviewed. Count each question once. Leave unknowns blank.</p>'
    for i, name in enumerate(act.SKILLS[subject]):
        a, n = v["skills"].get(name, ("", "")) if isinstance(v.get("skills"), dict) else ("", "")
        controls += f'<div class="act-input"><span>{e(name)}</span>'
        for key, label, value in [(f"hits{i}", "Correct", a), (f"count{i}", "Total", n)]:
            controls += f'<input aria-label="{e(name)} {label}" type="number" min="0" max="500" placeholder="{label}" name="{key}" value="{e(v.get(key, value))}">'
        controls += "</div>"
    controls += '</details>' + field("notes", "Shared notes (optional, up to 1,200 characters)", v.get("notes"), "area")
    controls += '<div class="actions">' + button("Save result") + link(PATH + "?subject=" + subject.lower(), "Cancel") + "</div>"
    return heading(("Edit " if session_id else "Log ") + subject + " work",
                   "Record the first submission. Keep corrections in the notes. Both family accounts can see this result.",
                   eyebrow="ACT preparation") + form(path, csrf, controls, style="panel narrow")

