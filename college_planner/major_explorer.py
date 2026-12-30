"""Research and the shared STEM exploration questionnaire."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import store, views


START = "/questionnaire/majors"
REPORT = START + "/report"
DATA_DIR = Path(__file__).with_name("major_exploration")
SURVEY_VERSION = 1
EXTRA_CHOICES = ("I’m not sure yet", "I need more information")
SECTIONS = json.loads((DATA_DIR / "questions.json").read_text(encoding="utf-8"))
QUESTIONS = [(section["title"], question) for section in SECTIONS for question in section["questions"]]
SECTION_STARTS = [index for index, (section, _) in enumerate(QUESTIONS) if index == 0 or section != QUESTIONS[index - 1][0]]
COUNT = len(QUESTIONS)
PREVIEW_START = next(index for index, (_, question) in enumerate(QUESTIONS) if question["id"] == "electrical-exposure")
PRIORITY_START = next(index for index, (_, question) in enumerate(QUESTIONS) if question["id"] == "want-first")
ACTIVITY_SHORTLIST = "activity-shortlist"
FIRST_ACTIVITY = "first-activity"
PRACTICE_FOCUS = "tried-hands-on"
PRACTICE_START = next(index for index, (_, question) in enumerate(QUESTIONS) if question["id"] == PRACTICE_FOCUS)
PRACTICE_FOLLOWUPS = ("small-parts", "hands-not-code", "repeat-after", "hurdle")
LEAVE_ACTIVITY_OPEN = "Choose later or leave this open"


class ChoiceError(store.InputError):
    """Keep the current question and the attempted choices visible for correction."""

    def __init__(self, message, step, attempt):
        super().__init__(message)
        self.step = step
        self.attempt = attempt


def response_path():
    return store.HARSHA_DATA / "responses" / "stem-major-exploration.json"


def draft(conn, profile_id):
    row = conn.execute("SELECT answers, position FROM major_exploration_drafts WHERE profile_id = ?", (profile_id,)).fetchone()
    return (store.decode(row["answers"]), row["position"]) if row else ({}, 0)


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def question_url(step):
    return f"{START}/questions?step={step}"


def hub(profile):
    att = views.link(REPORT, "Read the STEM majors report", "button")
    paths = views.link(START + "/questions", "Open the questionnaire", "button secondary")
    previews = views.link(REPORT + "#previews", "See examples of what students do")
    follow_up = views.link(question_url(PREVIEW_START), "Answer the short follow-up about the examples")
    download = ""
    if response_path().is_file():
        download = '<p>' + views.link(START + "/response", "Download the latest submitted response (JSON)") + "</p>"
    return views.heading("Explore STEM majors", "Read about the majors, then answer in your own time. You can do a few questions, take a break, and come back.") + f"""
    <section class="panel narrow">
      <h2>Start here, {views.e(profile["fields"]["name"])}</h2>
      <p>Pick what sounds interesting to you today. You can like several options, change your mind, or leave a question blank.
         If you are distracted or feel rushed, choose <strong>Save and pause</strong>. There is no time limit.</p>
      <p>Round buttons let you pick one. Square boxes let you pick several. Each question tells you how many you can choose.</p>
      <p>Both family accounts can see this draft and the submitted response. You choose when your answers are ready to submit.</p>
      <div class="actions">{att}{paths}</div>
      <p>Curious about a subject you haven’t tried? Open an example first. {previews}</p>
      <p>{follow_up}</p>
      {download}
    </section>
    <section class="panel narrow">
      <h2>Ask for help with a question</h2>
      <ol><li>Keep this page open and switch to the ChatGPT planning conversation.</li>
      <li>Copy the question and the choices, or use the ready-to-copy text under <strong>Help with this question</strong>.</li>
      <li>Ask ChatGPT to explain the choices using a short example for each. Come back when you are ready to choose.</li></ol>
      <p>You can ask several times. Leave out private information when you copy a question.</p>
    </section>"""


def choices_for(question):
    # Preserve existing answer indices for forms opened before the extra choices were added.
    return (*question["options"], *EXTRA_CHOICES, *question.get("additional_options", ()))


def answered(entry):
    return bool(entry.get("choices") or entry.get("note") or entry.get("practice_context"))


def answer_text(entry):
    if not entry:
        return "Skipped"
    text = "\n".join(entry.get("choices", [])) or "No choice"
    if entry.get("note"):
        text += "\n" + entry["note"]
    context = entry.get("practice_context")
    if context:
        text += "\nActivity used for this answer\n" + context["activity"]
        if context.get("example") and context["example"] != entry.get("note"):
            text += "\n" + context["example"]
    if entry.get("revisit"):
        text += "\nMarked to revisit"
    return text


def choice_field(question, selected):
    multiple = question.get("multiple", False)
    limit = question.get("limit")
    legend = "Choose one"
    if multiple:
        legend = f"Choose up to {limit}" if limit else "Choose any that fit"
    kind = "checkbox" if multiple else "radio"
    choices = []
    display_order = sorted(enumerate(choices_for(question)), key=lambda item: item[1] in EXTRA_CHOICES)
    for index, option in display_order:
        name = f"choice_{index}" if multiple else "choice"
        checked = " checked" if option in selected else ""
        choices.append(f'<label class="choice major-choice"><input type="{kind}" name="{name}" value="{index}"{checked}> {views.e(option)}</label>')
    if multiple:
        choices.append('<p class="small muted">Choose an unsure answer by itself. Leave every box empty to skip.</p>')
    else:
        choices.append('<label class="choice major-choice"><input type="radio" name="choice" value=""> Leave this question blank</label>')
    return f'<fieldset class="choices major-choices"><legend>{legend}</legend>{"".join(choices)}</fieldset>'


def practice_fields(question, answers, saved, entry):
    key = question["id"]
    if key == PRACTICE_FOCUS:
        activity = entry.get("practice_context", {}).get("activity", LEAVE_ACTIVITY_OPEN)
        prompt = "Pick one activity to use for the next four questions (optional)"
        return views.field("practice_activity", prompt, activity, options=(LEAVE_ACTIVITY_OPEN, *question["activity_choices"]))
    if key not in PRACTICE_FOLLOWUPS:
        return ""

    current = answers.get(PRACTICE_FOCUS, {}).get("practice_context", {})
    selected = saved.get("practice_context", {}) if answered(saved) else current
    if selected:
        context = f'<p><strong>Activity for this answer</strong> {views.e(selected["activity"])}</p>'
        if selected.get("example"):
            context += f'<p class="pre-wrap">{views.e(selected["example"])}</p>'
    else:
        context = "<p>You can choose one activity or leave this question open.</p>"
    context += f'<p>{views.link(question_url(PRACTICE_START), "Choose or change your practice activity")}</p>'
    if answered(saved) and selected != current:
        label = f'Use the current activity for this answer ({views.e(current["activity"])})' if current else "Leave the activity for this answer open"
        if current.get("example"):
            label += f' ({views.e(current["example"])})'
        context += f'<label class="choice major-choice"><input type="checkbox" name="use_current_activity" value="yes">{label}</label>'
    return '<div class="major-practice-context">' + context + views.hidden("shown_activity", fingerprint(current)) + "</div>"


def question_page(answers, step, csrf, *, attempt=None):
    escape = views.e
    count_answered = sum(answered(entry) for entry in answers.values())
    progress = f'<div class="progress-line"><progress aria-label="Questions answered" value="{count_answered}" max="{COUNT}"></progress><span>{count_answered} of {COUNT} answered</span></div>'
    report_link = f'<a class="button secondary" href="{REPORT}" target="_blank" rel="noopener">Read the report in a new tab</a>'
    top = views.heading("STEM majors questionnaire", "Choose one question at a time. Skip, pause, or change an answer whenever you like.",
                        report_link)
    sections = "".join(f'<li>{views.link(question_url(pos), QUESTIONS[pos][0])}</li>' for pos in SECTION_STARTS)
    section_menu = f'<details class="major-details"><summary>Jump to a section</summary><ul>{sections}</ul></details>'
    if step == COUNT:
        return top + review_page(answers, csrf, progress, section_menu)

    title, question = QUESTIONS[step]
    saved = answers.get(question["id"], {})
    entry = attempt if attempt is not None else saved
    flag = f'<label class="choice major-choice"><input name="revisit" type="checkbox" value="yes"{" checked" if entry.get("revisit") else ""}> Mark this to revisit. I might change my answer.</label>'
    fields = views.hidden("step", step) + views.hidden("original", fingerprint(saved))
    if question["id"] == PRACTICE_FOCUS:
        fields += choice_field(question, entry.get("choices", [])) + practice_fields(question, answers, saved, entry)
    else:
        fields += practice_fields(question, answers, saved, entry) + choice_field(question, entry.get("choices", []))
    fields += flag
    if question.get("note"):
        fields += views.field("note", question["note"], entry.get("note", ""), "area")
    actions = views.button("Save and continue", name="direction", value="next")
    if step:
        actions += views.button("Save and go back", name="direction", value="back", style="quiet")
    actions += views.button("Save and pause", name="direction", value="pause", style="secondary")
    actions += views.button("Save and review", name="direction", value="review", style="secondary")
    if question["id"] == FIRST_ACTIVITY:
        actions += views.button("Save and revisit first and backup choices", name="direction", value="priorities", style="secondary")
    body = views.form(START + "/questions", csrf, fields + f'<div class="actions">{actions}</div>')
    chat_prompt = ("I’m exploring STEM majors. Please explain this question and give one short example for each main choice. "
                   "Let me pick my own answer.\n\n" + question["prompt"] + "\n\n" + "\n".join("• " + option for option in question["options"]))
    related = ""
    preview = ""
    if question.get("reading"):
        reading_url = f'{REPORT}#{escape(question["reading"])}'
        if question["reading"].startswith("preview-"):
            preview = f'<p><a href="{reading_url}" target="_blank" rel="noopener">Read the short example in a new tab</a></p>'
        else:
            related = f'<p><a href="{reading_url}" target="_blank" rel="noopener">Open related reading in a new tab</a></p>'
    shortlist = ""
    if question["id"] == FIRST_ACTIVITY:
        picks = [option for option in answers.get(ACTIVITY_SHORTLIST, {}).get("choices", []) if option in question["options"]]
        if picks:
            shortlist = "<p><strong>Activities you picked</strong></p><ul>" + "".join(f"<li>{escape(item)}</li>" for item in picks) + "</ul>"
    help_panel = f"""<details class="major-details"><summary>Help with this question</summary>{related}
    <p>Copy this text into the ChatGPT planning conversation to ask for examples.</p>
    <label class="field"><span>Text to copy</span><textarea readonly rows="5">{escape(chat_prompt)}</textarea></label></details>"""
    return top + f"""<section class="panel question">{progress}
    <p class="muted">{escape(title)} · Question {step + 1} of {COUNT}</p>
    <h2>{escape(question["prompt"])}</h2><p>{escape(question["example"])}</p>{preview}{shortlist}
    {body}{help_panel}{section_menu}</section>"""


def review_page(answers, csrf, progress, section_menu):
    def rows(start, end):
        return "".join(
            f'<li><div><strong>{views.e(question["prompt"])}</strong><p>{views.e(answer_text(answers.get(question["id"])))}</p></div>'
            f'{views.link(question_url(index), "Edit", "button quiet")}</li>'
            for index, (_, question) in enumerate(QUESTIONS[start:end], start)
        )

    marked = [(index, q) for index, (_, q) in enumerate(QUESTIONS) if answers.get(q["id"], {}).get("revisit")]
    revisit = ""
    if marked:
        links = "".join(f'<li>{views.link(question_url(index), q["prompt"])}</li>' for index, q in marked)
        revisit = f"<h3>Answers you marked to revisit</h3><ul>{links}</ul>"
    last_file = response_path()
    saved = '<p>' + views.link(START + "/response", "Download the latest submitted response (JSON)") + "</p>" if last_file.is_file() else ""
    grouped = ""
    for start, end in zip(SECTION_STARTS, SECTION_STARTS[1:] + [COUNT]):
        grouped += (f'<details class="major-details"><summary>{views.e(QUESTIONS[start][0])}</summary>'
                    f'<ul class="review-list">{rows(start, end)}</ul></details>')
    send = ""
    if any(answered(entry) for entry in answers.values()):
        confirmation = ('<label class="choice major-choice"><input type="checkbox" required name="confirm" value="yes"> '
                        'I’m Harsha. These are my answers, and I’m ready to share them for the next planning session.</label>')
        send = views.form(START + "/submit", csrf, views.hidden("reviewed", fingerprint(answers))
                          + confirmation + views.button("Submit my response"))
    return f"""<section class="panel question"><h2>Review your answers</h2>{progress}
    <p>You can leave answers blank. If you were rushed or distracted, you can reopen the question or mark it to revisit.
    When you submit, both family accounts can download the response for your next planning session.</p>
    {revisit}{grouped}{saved}<div class="major-submit">{send}</div>{section_menu}</section>"""


def save_question(conn, profile_id, form):
    try:
        step = int(form.get("step", ""))
        if not 0 <= step < COUNT:
            raise ValueError
        direction = form["direction"]
        question = QUESTIONS[step][1]
        destinations = {"next": step + 1, "back": max(0, step - 1), "pause": step, "review": COUNT}
        if question["id"] == FIRST_ACTIVITY:
            destinations["priorities"] = PRIORITY_START
        position = destinations[direction]
        options = choices_for(question)
        raw_choice = form.get("choice", "")
        if raw_choice:
            choice_index = int(raw_choice)
            if not 0 <= choice_index < len(options):
                raise ValueError
        if question.get("multiple") and not raw_choice:
            choices = [option for index, option in enumerate(options) if form.get(f"choice_{index}") == str(index)]
        else:
            choices = [options[choice_index]] if raw_choice else []
    except (KeyError, ValueError):
        raise store.InputError("Open a question and choose one of the listed answers.") from None

    answers, _ = draft(conn, profile_id)
    key = question["id"]
    saved = answers.get(key, {})
    if form.get("original") != fingerprint(saved):
        raise store.InputError("This answer changed in another tab. Open the question again to see the latest answer.")
    note = form.get("note", "").strip()[:2000] if question.get("note") else ""
    revisit = form.get("revisit") == "yes"
    entry = {"choices": choices, "note": note, "revisit": revisit}
    if key == PRACTICE_FOCUS:
        activity = form.get("practice_activity", saved.get("practice_context", {}).get("activity", LEAVE_ACTIVITY_OPEN))
        if activity in question["activity_choices"]:
            entry["practice_context"] = {"activity": activity, "example": note}
        elif activity != LEAVE_ACTIVITY_OPEN:
            raise ChoiceError("Choose one activity from the list, or leave it open.", step, entry)
    if key in PRACTICE_FOLLOWUPS and answered(entry):
        reference = saved.get("practice_context", {})
        use_current = form.get("use_current_activity") == "yes"
        if (use_current or not answered(saved)) and "shown_activity" in form:
            current = answers.get(PRACTICE_FOCUS, {}).get("practice_context", {})
            if form["shown_activity"] != fingerprint(current):
                raise ChoiceError("The practice activity changed. Check the activity shown before saving your answer.", step, entry)
            reference = current
        if reference:
            entry["practice_context"] = reference
    exclusive = (*EXTRA_CHOICES, *question.get("exclusive", ()))
    if len(choices) > 1:
        for choice in choices:
            if choice in exclusive:
                raise ChoiceError(f"Choose “{choice}” by itself, or uncheck it to keep your other picks.", step, entry)
    limit = question.get("limit")
    if limit and len(choices) > limit:
        raise ChoiceError(f"Choose up to {limit}. Uncheck any extras, then save when you’re ready.", step, entry)
    if answered(entry) or revisit:
        answers[key] = entry
    else:
        answers.pop(key, None)
    conn.execute("""INSERT INTO major_exploration_drafts(profile_id, answers, position) VALUES (?, ?, ?)
        ON CONFLICT(profile_id) DO UPDATE SET answers = excluded.answers, position = excluded.position""",
                 (profile_id, store.encode(answers), position))
    return START if direction == "pause" else question_url(position)


def submit(conn, profile, form):
    if form.get("confirm") != "yes":
        raise store.InputError("Harsha can confirm when he is ready to share his answers.")
    answers, _ = draft(conn, profile["id"])
    if form.get("reviewed") != fingerprint(answers):
        raise store.InputError("The draft changed after this review page opened. Review the latest answers before submitting.")
    if not any(answered(entry) for entry in answers.values()):
        raise store.InputError("Answer at least one question before submitting.")
    payload = {
        "format": "college-journey-stem-major-exploration",
        "version": SURVEY_VERSION,
        "profile": "harsha",
        "respondent": profile["fields"]["name"],
        "submitted_at": store.stamp(),
        "scope": "Computing, electronics, mechanical engineering, robotics, related combinations, and other interests the student chooses to flag.",
        "planning_note": ("Use the student’s stated preferences and concrete examples to propose exploration priorities. "
                          "Preserve ties and distinguish skipped, unsure, needs information, and marked to revisit. "
                          "Distinguish tasks the student read about, watched, tried, and chose to repeat. "
                          "Use each practice_context to identify the particular activity and setup an answer refers to. "
                          "Compare familiarity and interest separately. Keep a field open for a beginner example or a lab visit when the student has had little exposure. "
                          "Read activity-shortlist as an unordered set of interests and first-activity as the student’s preferred next trial. "
                          "Use pair-choice to identify combinations the student wants to compare. Preserve undecided or tied choices. "
                          "Discuss any preferred tools or setups and compare the first-year courses and backup options for the leading interests."),
        "next_session": {
            "first_major_area": answers.get("want-first", {}),
            "other_major_areas": answers.get("want-second", {}),
            "degree_combinations": answers.get("pair-choice", {}),
            "activity_shortlist": answers.get(ACTIVITY_SHORTLIST, {}),
            "activity_to_try_first": answers.get(FIRST_ACTIVITY, {}),
        },
        "responses": [
            {"id": q["id"], "section": section, "question": q["prompt"], "example": q["example"], "guide_section": q.get("reading"),
             "selection_mode": "multiple" if q.get("multiple") else "single",
             "status": "answered" if answered(answers.get(q["id"], {})) else "skipped",
             **({"choices": [], "note": "", "revisit": False} | answers.get(q["id"], {}))}
            for section, q in QUESTIONS
        ],
    }
    path = response_path()
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(serialized)
        temporary.replace(path)
    except OSError:
        raise store.InputError("The response file could not be saved. Your draft is still available. Try submitting again.") from None
    finally:
        if temporary and temporary.exists():
            temporary.unlink(missing_ok=True)
