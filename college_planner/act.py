"""Scored ACT results and untimed work have different denominators and sources."""

from collections import Counter
from datetime import date, datetime
import json
import math

from . import store

SUBJECTS = ("Reading", "English")
OFFICIAL = "Official ACT"
TUTORIAL = "Tutorial"
KINDS = ("Practice set", "Practice section", OFFICIAL)
SETTINGS = ("Independent", "Supervised", "Someone nearby")
STUDIO_SETTINGS = ("Independent", "Someone nearby", "Supervised")
ROUND_THREE_MODES = ("Guided steps", "Guided steps", "Standard choices", "Standard choices", "Later check")
ROUND_FOUR_PASSAGES = (
    ("Short baseline", 5), ("Long baseline", 9), ("Guided practice", 6), ("Guided long practice", 9),
    ("Next-day short check", 5), ("Next-day long check", 9), ("Guided comparison", 9), ("Independent finish", 9),
)
ROUND_FOUR_SETTINGS = {"Alone": "Independent", "Someone nearby": "Someone nearby", "Teacher present": "Supervised"}
SKILLS = {
    "Reading": {
        "Inference": "Link an earlier concern to a later action. Which two phrases support the motive?",
        "Exception": "For NOT or EXCEPT, cross out three supported choices. Check planned versus completed actions.",
        "Main idea": "Connect the opening problem to the ending in a short sentence before comparing answers.",
        "Purpose": "Cover one paragraph. What would the reader lose without it?",
        "Evidence": "Point to the fewest words that support the answer and rule out a close alternative.",
        "Exact detail": "Check the person, action, source and time against the sentence.",
        "Structure": "Mark the turn between paragraphs and explain what changed.",
        "Meaning": "Substitute each possible meaning into the original sentence and check the tone.",
        "Both texts": "Find one phrase in each text before choosing what both authors support.",
        "Data": "Check the labels and units before comparing the numbers.",
        "Cause": "Separate what happened first from what actually explains the change.",
        "Sequence": "Put the events in time order, including any flashbacks.",
        "Point of view": "Identify the speaker and the phrase that reveals their attitude.",
        "Key Ideas and Details": "Identify the central change, then find one supporting detail early and one late.",
        "Craft and Structure": "Explain how one sentence changes the purpose or tone of a paragraph.",
        "Integration of Knowledge and Ideas": "Check a claim against both sources before choosing.",
    },
    "English": {
        "Production of Writing": "Name the paragraph’s job. For each add, delete or move question, explain what the sentence contributes.",
        "Conventions of Standard English": "Find the subject and verb on each side of a join. Check for a fragment or comma splice.",
        "Knowledge of Language": "Choose the shortest precise wording that keeps the writer’s tone and meaning.",
        "Sentence boundaries": "Mark complete clauses and repair one run-on in two ways.",
        "Punctuation": "Identify introductory and nonessential phrases before placing commas.",
        "Agreement": "Pair the verb with the subject, skipping the words between them.",
        "Transitions": "Predict whether the next idea contrasts, follows or explains before choosing a transition.",
        "Organization": "Find the sentence that introduces the idea before placing its example.",
        "Concision": "Remove repeated meaning, then check that the remaining sentence is precise.",
    },
}


def require(test, message="Check the scores and counts in this result."):
    if not test:
        raise store.InputError(message)


def integer(value, low, high):
    require(type(value) is int and low <= value <= high)
    return value


def number(form, name, low, high, optional=False):
    value = form.get(name, "").strip()
    if optional and not value:
        return None
    require(value.isascii() and value.isdecimal() and len(value) <= 5, "Enter whole numbers for the scores and counts.")
    return integer(int(value), low, high)


def manual(form):
    subject, kind = form.get("subject"), form.get("kind")
    require(subject in SUBJECTS and kind in KINDS, "Choose a subject and a result type.")
    title = form.get("title", "").strip()
    require(0 < len(title) <= 120, "Enter a passage or test name of up to 120 characters.")
    try:
        day = date.fromisoformat(form.get("day", ""))
    except ValueError:
        raise store.InputError("Choose a valid session date.") from None
    require(day <= date.today(), "Choose a date on or before today.")
    total = number(form, "total", 1, 500)
    score = number(form, "score", 0, total)
    scale = number(form, "scale", 1, 36, optional=True)
    require(kind != OFFICIAL or scale, "Enter the reported ACT section score.")
    require(kind != KINDS[0] or scale is None, "A practice set has no ACT scale score.")
    setting = form.get("setting")
    require(setting in SETTINGS, "Choose the setting for this session.")
    skills = {}
    for i, name in enumerate(SKILLS[subject]):
        hits = number(form, f"hits{i}", 0, score, optional=True)
        count = number(form, f"count{i}", 1, total, optional=True)
        if hits is None and count is None:
            continue
        require(count and hits is not None and hits <= count, f"Enter correct and total counts for {name}.")
        skills[name] = [hits, count]
    require(sum(v[0] for v in skills.values()) <= score and
            sum(v[1] - v[0] for v in skills.values()) <= total - score,
            "Skill totals cannot exceed the session’s correct or missed questions. Count each question once.")
    return dict(day=day.isoformat(), title=title, subject=subject, kind=kind, total=total, score=score,
                scale=scale, setting=setting if kind != OFFICIAL else "Test center",
                help="help" in form, repeat="repeat" in form, skills=skills,
                seconds=number(form, "seconds", 0, 86400, optional=True),
                notes=form.get("notes", "").strip()[:1200])


def local_time(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo is not None)
    return dt.astimezone()


def summarize(title, day, answers):
    require(isinstance(title, str) and 0 < len(title.strip()) <= 120)
    require(0 < len(answers) <= 50)
    skills = {}
    for tag, right, matched, hint in answers:
        name = "Exact detail" if tag == "Detail" else tag
        require(name in SKILLS["Reading"])
        counts = skills.setdefault(name, [0, 0])
        counts[0] += int(right)
        counts[1] += 1
    return dict(title=title, day=day, subject="Reading", kind=TUTORIAL, total=len(answers),
                score=sum(v[0] for v in skills.values()), skills=skills, scale=None,
                evidence=sum(ok and matched for _, ok, matched, _ in answers),
                hints=sum(hint for _, _, _, hint in answers),
                without_clue=sum(ok and not hint for _, ok, _, hint in answers))


def overlap(selected, suggested, *, allow_empty=False):
    for values, minimum in ((selected, 0 if allow_empty else 1), (suggested, 1)):
        require(isinstance(values, list) and minimum <= len(values) <= 30)
        for n in values:
            integer(n, 1, 100)
    return bool(set(selected).intersection(suggested))


def milliseconds(value):
    require(type(value) in (int, float) and 0 <= value <= 1e12 and math.isfinite(value))
    return value


def round_one(data, practice_day):
    day = practice_day or local_time(data["created"]).date().isoformat()
    for group in data["sets"]:
        if not group["finished"]:
            continue
        n = integer(group["lesson"], 1, 8)
        answers = []
        for a in group["answers"]:
            require(a["firstChoice"] in tuple("ABCD") and a["bestChoice"] in tuple("ABCD"))
            require(type(a["hintBeforeAnswer"]) is bool)
            answers.append((a["skill"], a["firstChoice"] == a["bestChoice"],
                            overlap(a["firstEvidence"], a["suggestedEvidence"]), a["hintBeforeAnswer"]))
        row = summarize(group["title"], day, answers)
        require((row["total"], row["score"], row["hints"], row["without_clue"]) ==
                (group["total"], group["first"], group["hints"], group["solo"]))
        yield f"round1-{n}", row | dict(round=1, passage=n, setting="Self-paced", help=bool(row["hints"]),
                                       repeat=False, seconds=None)


def round_two(data):
    progress = data["progress"]
    require(progress["version"] == 2 and len(progress["sets"]) == 4)
    require(len(data["summary"]) == len(data["details"]))
    # Summary and details follow submission order, progress follows passage order.
    for summary, detail in zip(data["summary"], data["details"]):
        k = integer(summary["k"], 0, 3)
        d = progress["sets"][k]
        require(d["done"] is True and detail["title"] == summary["title"])
        require(len(detail["answers"]) == len(d["items"]) == 9)
        require(all(type(d[key]) is bool for key in ("familiar", "help", "distraction")))
        start, end = local_time(d["start"]), local_time(d["finish"])
        require(end >= start)
        read, answer = milliseconds(d["read"]), milliseconds(d["answer"])
        answers = []
        for i, (a, item) in enumerate(zip(detail["answers"], d["items"])):
            require(a["number"] == i + 1 and a["evidence"] == item["p"])
            integer(item["a"], 0, 3)
            require(all(isinstance(a[x], str) and a[x] for x in ("choice", "answer")))
            answers.append((a["skill"], a["choice"] == a["answer"], overlap(item["p"], a["suggested"]), False))
        row = summarize(detail["title"], end.date().isoformat(), answers)
        require(row["score"] == summary["score"] and row["evidence"] == summary["proof"])
        setting = STUDIO_SETTINGS[integer(d["setting"], 0, 2)]
        yield f"round2-{k+1}", row | dict(
            round=2, passage=k+1, setting=setting, help=d["help"], repeat=d["familiar"],
            interrupted=d["distraction"], layout="Booklet" if d.get("book") else "Study view",
            finished=end.timestamp(), same_day=start.date() == end.date(),
            seconds=round((read + answer) / 1000),
            read_seconds=round(read / 1000), pauses=integer(d["pauses"], 0, 1000000),
            unsure=integer(summary["uncertain"], 0, 9), deferred=d.get("deferred") is True)


def round_three(data):
    progress = data["progress"]
    sets = progress["sets"]
    require(progress["version"] == 3 and isinstance(sets, list) and len(sets) == len(ROUND_THREE_MODES))
    require(isinstance(data["summary"], list))
    seen = set()
    for summary in data["summary"]:
        k = integer(summary["k"], 0, len(sets) - 1)
        require(k not in seen)
        seen.add(k)
        group = sets[k]
        require(group["phase"] == "done" and group["finish"] == summary["finish"])
        # The tutorial omits answers and scores until the passage has been reviewed.
        if summary.get("pendingReview") is True:
            require(summary["reviewed"] is None and group["reviewed"] is None)
            continue
        require(summary["reviewed"] and summary["reviewed"] == group["reviewed"])
        require(summary["mode"] == ROUND_THREE_MODES[k])
        require(len(summary["answers"]) == len(group["items"]) == 5)
        require(all(type(group[key]) is bool and summary[key] is group[key]
                    for key in ("help", "familiar", "interrupted")))
        start, end = local_time(group["start"]), local_time(group["finish"])
        require(end >= start and summary["start"] == group["start"])
        read, elapsed = milliseconds(group["read"]), milliseconds(summary["ms"])
        require(read == summary["read"] and read <= elapsed)
        answers = []
        unsure = 0
        guided = k < 2
        for i, (a, item) in enumerate(zip(summary["answers"], group["items"]), 1):
            integer(item["a"], 0, 3)
            require(a["number"] == i and all(isinstance(a[x], str) and a[x] for x in ("choice", "answer")))
            correct = a["choice"] == a["answer"]
            require(a["correct"] is correct)
            require(a["confidence"] in ("Sure", "Unsure") and a["confidence"] == item["confidence"])
            unsure += a["confidence"] == "Unsure"
            matched = False
            if guided:
                require(a["selected"] == item["refs"] and item["noRef"] is (not item["refs"]))
                matched = overlap(a["selected"], a["suggested"], allow_empty=True)
                require(a["match"] is matched)
            answers.append((a["skill"], correct, matched, False))
        row = summarize(summary["title"], end.date().isoformat(), answers)
        require(row["score"] == integer(summary["score"], 0, 5) and unsure == integer(summary["unsure"], 0, 5))
        if guided:
            # The exported match count includes evidence selected for incorrect answers.
            require(sum(a[2] for a in answers) == integer(summary["matched"], 0, 5))
        else:
            require(summary["matched"] is None)
            del row["evidence"]
        setting = STUDIO_SETTINGS[integer(group["setting"], 0, 2)]
        yield f"round3-{k+1}", row | dict(
            round=3, passage=k+1, setting=setting, help=group["help"], repeat=group["familiar"],
            interrupted=group["interrupted"], layout=summary["mode"], finished=end.timestamp(),
            seconds=round(elapsed / 1000), read_seconds=round(read / 1000),
            pauses=integer(group["pauses"], 0, 1000000), unsure=unsure)
    if seen and not any(s["reviewed"] for s in data["summary"]):
        raise store.InputError("Finish reviewing a Round 3 passage, then use Save a copy and import the new backup.")


def round_four(data):
    # Studio 4 starts its own version numbering. Only reviewed sets appear in summary.
    progress = data["progress"]
    sets, summaries = progress["sets"], data["summary"]
    require(type(progress["version"]) is int and progress["version"] == 1)
    require(isinstance(sets, list) and len(sets) <= len(ROUND_FOUR_PASSAGES))
    require(isinstance(summaries, list))
    require(summaries, "Finish reviewing a Round 4 passage, then save and import a new backup.")
    for summary in summaries:
        n = integer(summary["passage"], 1, len(sets))
        group = sets[n-1]
        mode, total = ROUND_FOUR_PASSAGES[n-1]
        require(group["i"] == n-1 and summary["mode"] == mode)
        require(summary["total"] == len(summary["answers"]) == len(group["items"]) == total)
        require(summary["start"] == group["start"] and summary["submitted"] == group["finish"]
                and summary["reviewed"] == group["reviewed"])
        end = local_time(group["finish"])
        require(local_time(group["start"]) <= end <= local_time(group["reviewed"]))
        setting = ROUND_FOUR_SETTINGS[group["setting"]]
        exposure = group["exposure"]
        require(exposure in ("New", "Repeat", "Unknown") and exposure == summary["exposure"])
        require(group["setting"] == summary["setting"] and type(group["help"]) is bool
                and group["help"] is summary["help"] and type(group["interrupt"]) is bool
                and group["interrupt"] is summary["interruption"])
        read, answer = milliseconds(group["read"]), milliseconds(group["answer"])
        require(read == summary["readMs"] and answer == summary["answerMs"]
                and read + answer == summary["activeMs"] and group["pauses"] == summary["pauses"])
        answers = []
        unsure = recovered = 0
        for a, item in zip(summary["answers"], group["items"]):
            integer(item["a"], 0, 3)
            require(all(isinstance(a[x], str) and a[x] for x in ("choice", "key")))
            correct = a["choice"] == a["key"]
            require(a["correct"] is correct)
            require(a["confidence"] in ("Sure", "Unsure") and a["confidence"] == item["conf"])
            unsure += a["confidence"] == "Unsure"
            if correct:
                require(a["afterClue"] is None and item.get("retry") is None)
            else:
                integer(item["retry"], 0, 3)
                require(isinstance(a["afterClue"], str) and a["afterClue"])
                recovered += a["afterClue"] == a["key"]
            skill = "Both texts" if a["skill"] == "Comparison" else a["skill"]
            answers.append((skill, correct, False, False))
        row = summarize(summary["title"], end.date().isoformat(), answers)
        del row["evidence"]  # Written explanations are private and have no automatic score.
        require(row["score"] == integer(summary["first"], 0, total) and unsure == integer(summary["unsure"], 0, total))
        retries = total - row["score"]
        require(retries == integer(summary["retries"], 0, total) and recovered == integer(summary["recovered"], 0, retries))
        require(summary["refresher"] in (("Yes", "No") if n > 4 else (None,)))
        yield f"round4-{n}", row | dict(
            round=4, passage=n, setting=setting, help=group["help"], repeat=exposure == "Repeat",
            exposure=exposure, guided=mode.startswith("Guided"), refresher=summary["refresher"],
            interrupted=group["interrupt"], layout=mode, finished=end.timestamp(),
            seconds=round((read + answer) / 1000), read_seconds=round(read / 1000),
            pauses=integer(group["pauses"], 0, 1000000), unsure=unsure, retries=retries, recovered=recovered)


def import_results(conn, profile_id, payload, practice_day=None):
    try:
        data = json.loads(payload)
        if data["course"] == "Harsha Reading 1":
            entries = list(round_one(data, practice_day))
        elif data["course"] == "Harsha Reading Studio 2":
            entries = list(round_two(data))
        elif data["course"] == "Harsha Reading Studio 3":
            entries = list(round_three(data))
        elif data["course"] == "Harsha Reading Studio 4":
            entries = list(round_four(data))
        else:
            raise ValueError()
        require(entries, "This backup has no submitted passages yet.")
        require(len(dict(entries)) == len(entries))
    except store.InputError:
        raise
    except (KeyError, IndexError, AttributeError, ValueError, TypeError, OverflowError, OSError, RecursionError):
        raise store.InputError("Choose a valid reading results JSON file from Rounds 1–4.") from None

    added = 0
    for key, row in entries:
        if store.add_act_session(conn, profile_id, row, key):
            added += 1
        else:
            old = conn.execute("SELECT fields FROM act_sessions WHERE profile_id=? AND source_key=?",
                               (profile_id, key)).fetchone()
            previous = store.decode(old["fields"])
            # A later export of the same round can have a different export date.
            if row["round"] == 1:
                row["day"] = previous["day"]
            require(previous == row, "A saved passage has different first results. Check the original before importing. No changes saved.")
    return added


def comparable(row):
    return (row["kind"] != OFFICIAL and not row["help"] and not row["repeat"]
            and not row.get("guided") and row.get("exposure") != "Unknown"
            and row["setting"] in SETTINGS[:2])


def totals(rows):
    return sum(r["score"] for r in rows), sum(r["total"] for r in rows)


def skill_totals(rows):
    right, total = Counter(), Counter()
    for r in rows:
        for name, (hits, count) in r["skills"].items():
            right[name] += hits
            total[name] += count
    return {name: (right[name], count) for name, count in total.items()}


def coaching(subject, rows):
    practice = [r for r in rows if r["kind"] != OFFICIAL]
    fresh = [r for r in practice if comparable(r)]
    recent = [r for r in fresh if r["skills"]][-4:] or [r for r in practice if r["skills"]][-8:]
    source = "recent practice"
    if not recent:
        recent = [r for r in rows if r["kind"] == OFFICIAL and r["skills"]][-1:]
        source = "the latest ACT breakdown"
    scores = skill_totals(recent)
    misses = sorted((name for name, (a, n) in scores.items() if a < n),
                    key=lambda name: (scores[name][0] - scores[name][1], scores[name][0]/scores[name][1]))
    if not scores:
        return [("Start a baseline", "Try a new set independently. Record first answers by skill before reviewing corrections.")]
    if not misses:
        return [("Check transfer", "Try an unfamiliar set. Explain the evidence or editing rule for two answers before checking the key.")]
    return [(name, f"{scores[name][1]-scores[name][0]} missed out of {scores[name][1]} in {source}. "
             + SKILLS[subject][name]) for name in misses[:2]]

