"""Render the major cards and campus index from the researched program data."""

import json
from pathlib import Path

from . import views
from .major_explorer import PRIORITY_START, question_url

DIRECTORY = Path(__file__).with_name("major_exploration")
CATALOG = {major["id"]: major for group in json.loads((DIRECTORY / "majors.json").read_text(encoding="utf-8"))
           for major in group["majors"]}
STARTING_MAJORS = {
    "cs": "Write programs and solve problems with algorithms.",
    "software": "Build, test, and improve software as part of a team.",
    "computer": "Make processors, sensors, and code work together.",
    "electrical": "Design circuits and systems for power or signals.",
    "ece": "Study circuits, computer hardware, and code in one degree.",
    "mechanical": "Design and test parts, machines, and systems that manage heat.",
    "robotics": "Combine moving parts, electronics, and code in a machine.",
}
RELATED_GROUPS = (
    ("computing", "More computing and software", (
        "cse", "ai", "data", "cyber", "it", "applied-computing", "interdisciplinary", "networks", "info-systems", "game",
    )),
    ("electronics", "More electrical engineering and electronics", (
        "semiconductor", "electrical-tech", "engineering-physics",
    )),
    ("engineering", "More mechanical engineering, manufacturing, and robotics", (
        "robotics-tech", "mechatronics-tech", "engineering-technology", "automation-tech", "mech-tech", "manufacturing-data",
        "aerospace", "aero-tech", "industrial", "materials",
    )),
)
REPORT_MAJORS = tuple(STARTING_MAJORS) + tuple(
    key for _, _, majors in RELATED_GROUPS for key in majors
)

SCHOOLS = {
    "MST": ("Missouri S&T", "Rolla", "missouri-st", "mst-catalog"),
    "KSU": ("Kansas State", "Manhattan", "kansas-state", "ksu-catalog"),
    "MU": ("University of Missouri (Mizzou)", "Columbia", "mizzou", "mu-catalog"),
    "KU": ("University of Kansas", "Lawrence", "university-kansas", "ku-degrees"),
    "UMKC": ("University of Missouri–Kansas City", "Kansas City", "umkc", "umkc-catalog"),
    "ISU": ("Iowa State", "Ames", "iowa-state", "isu-catalog"),
    "SIUE": ("SIU Edwardsville", "Edwardsville", "siu-edwardsville", "siue-catalog"),
    "UNL": ("University of Nebraska–Lincoln", "Lincoln", "nebraska-lincoln", "unl-catalog"),
    "UI": ("University of Iowa", "Iowa City", "university-iowa", "iowa-catalog"),
    "PU": ("Purdue University", "West Lafayette", "purdue-west-lafayette", "pu-majors"),
}

SOURCES = {
    "mst-catalog": ("Missouri S&T degree catalog", "https://catalog.mst.edu/undergraduate/degreeprogramsandcourses/"),
    "mst-ce": ("Missouri S&T Computer Engineering curriculum", "https://catalog.mst.edu/undergraduate/degreeprogramsandcourses/computerengineering/"),
    "mst-dual": ("Missouri S&T Electrical Engineering and the EE–CompE dual degree", "https://ece.mst.edu/academic-programs/electrical-engineering/undergraduate-degree/"),
    "mst-chip": ("Missouri S&T Semiconductor Engineering curriculum", "https://catalog.mst.edu/undergraduate/degreeprogramsandcourses/semiconductorengineering/"),
    "mst-ai": ("Missouri S&T department AI degree page", "https://cs.mst.edu/academicprogramsdev/bachelorsdegreeinartificialintelligence/"),
    "mst-employ": ("Missouri S&T career center hiring and outcome reports", "https://career.mst.edu/about/stats/"),
    "ksu-catalog": ("Kansas State majors directory", "https://www.k-state.edu/academics/majors-programs/"),
    "ksu-eng": ("Kansas State Engineering course maps", "https://engg.k-state.edu/academics/undergraduate/degree-maps/"),
    "ksu-etm": ("Kansas State Engineering Technology Management in Manhattan", "https://engg.k-state.edu/academics/undergraduate/engineering-technology-management/"),
    "ksu-salina-robotics": ("Kansas State Robotics and Autonomous Systems in Salina", "https://www.salina.k-state.edu/academics/degree-options/robotics-autonomous-systems/"),
    "ksu-robotics-catalog": ("Kansas State Robotics and Autonomous Systems BS catalog", "https://catalog.k-state.edu/programs/BRAAS/about-the-program-aoYks"),
    "ksu-ag": ("Kansas State Agriculture majors", "https://www.ag.k-state.edu/academics/majors-programs/"),
    "ksu-outcomes": ("Kansas State reported graduate employers", "https://www.k-state.edu/news/articles/2025/02/kstate-students-find-success-in-careers-and-further-education-after-graduation.html"),
    "k-ece": ("Kansas State Electrical and Computer Engineering careers and employers", "https://ece.k-state.edu/academics/undergraduate/careers/"),
    "k-me": ("Kansas State Mechanical Engineering careers", "https://www.mne.k-state.edu/academics/undergraduate/careers/"),
    "mu-catalog": ("Mizzou degree and emphasis catalog", "https://catalog.missouri.edu/degreesanddegreeprograms/"),
    "ku-degrees": ("KU bachelor’s degree directory", "https://degrees.ku.edu/undergraduate/bachelors/"),
    "ku-eng": ("KU School of Engineering catalog", "https://catalog.ku.edu/engineering/"),
    "umkc-catalog": ("UMKC academic program catalog", "https://catalog.umkc.edu/academic-programs/"),
    "umkc-ece": ("UMKC Electrical and Computer Engineering", "https://sse.umkc.edu/academics/programs/electrical-and-computer-engineering.php"),
    "umkc-urban": ("UMKC Urban Planning + Design", "https://sse.umkc.edu/academics/programs/urban-planning-plus-design.html"),
    "isu-catalog": ("Iowa State undergraduate programs", "https://www.iastate.edu/academics/majors-minors-certificates"),
    "isu-cyber": ("Iowa State Cyber Security Engineering curriculum", "https://catalog.iastate.edu/collegeofengineering/cybersecurityengineering/"),
    "isu-ag": ("Iowa State Agriculture and Life Sciences outcomes by major", "https://career.cals.iastate.edu/files/inline-files/Detailed%20Dept%20First%20Dest%20Info%202024.pdf"),
    "isu-outcomes": ("Iowa State Liberal Arts and Sciences career outcomes database", "https://careers.las.iastate.edu/how-we-can-help/career-outcomes-database/"),
    "siue-catalog": ("SIUE undergraduate program catalog", "https://www.siue.edu/academics/undergraduate/degrees-and-programs/index.shtml"),
    "siue-robot": ("SIUE Mechatronics and Robotics Engineering catalog", "https://www.siue.edu/academics/undergraduate/degrees-and-programs/mechatronics/"),
    "unl-catalog": ("Nebraska undergraduate major catalog", "https://catalog.unl.edu/undergraduate/majors/"),
    "unl-robot": ("Nebraska Robotics Engineering curriculum", "https://catalog.unl.edu/undergraduate/engineering/robotics/"),
    "iowa-catalog": ("University of Iowa degree directory", "https://admissions.uiowa.edu/areas-of-study"),
    "ui-cse": ("University of Iowa Computer Science and Engineering curriculum", "https://catalog.registrar.uiowa.edu/engineering/electrical-computer-engineering/computer-science-engineering-bse/"),
    "ui-outcomes": ("University of Iowa first-destination outcomes", "https://careers.uiowa.edu/post-grad-data"),
    "iowa-employ": ("University of Iowa engineering employers", "https://engineering.uiowa.edu/top-employers-hiring-engineering-graduates"),
    "pu-majors": ("Purdue major finder with campus filter", "https://admissions.purdue.edu/academics/majors/"),
    "pu-science": ("Purdue College of Science 2026 course maps", "https://purdue.edu/science/Current_Students/majors/index.html"),
    "pu-eng": ("Purdue 2026–27 engineering major and concentration list", "https://engineering.purdue.edu/Engr/Academics/Undergraduate/majors/2026-27"),
    "pu-tech": ("Purdue Polytechnic course plans", "https://polytechnic.purdue.edu/current-students/plans-study"),
    "pu-ag": ("Purdue Agriculture undergraduate major list", "https://ag.purdue.edu/students/majors.html"),
    "pu-ai-ba": ("Purdue AI pathways compared", "https://cla.purdue.edu/academic/philosophy/students/undergraduate/majors/artificial-intelligence/index.html"),
    "pu-robot": ("Purdue West Lafayette Robotics Engineering Technology", "https://polytechnic.purdue.edu/academics/robotics-engineering-technology"),
    "pu-outcomes": ("Purdue West Lafayette first-destination dashboard", "https://www.cco.purdue.edu/data"),
    "pu-business": ("Purdue Business career outcomes by major", "https://new.business.purdue.edu/careers/outcomes/data-by-major.php"),
    "engineering-jobs": ("BLS engineering and architecture occupations", "https://www.bls.gov/ooh/architecture-and-engineering/"),
    "computing": ("BLS computing occupations and degree outcomes", "https://www.bls.gov/ooh/computer-and-information-technology/"),
    "math-jobs": ("BLS mathematics occupations", "https://www.bls.gov/ooh/math/"),
    "science": ("BLS life and physical science occupations", "https://www.bls.gov/ooh/life-physical-and-social-science/"),
    "health-jobs": ("BLS healthcare occupations", "https://www.bls.gov/ooh/healthcare/"),
    "burns": ("Burns & McDonnell early-career listings", "https://burnsmcd-college.jobs/jobs/"),
    "rockwell": ("Rockwell Automation careers", "https://www.rockwellautomation.com/en-us/company/careers.html"),
    "eli": ("Eli Lilly student and graduate careers", "https://careers.lilly.com/us/en/students"),
    "medtech": ("Medtronic careers", "https://www.medtronic.com/en-us/our-company/careers.html"),
    "esri": ("Esri early-career opportunities", "https://www.esri.com/en-us/about/careers/students"),
    "intel": ("Intel student and graduate careers", "https://jobs.intel.com/en/students"),
    "nvidia": ("NVIDIA university recruiting", "https://www.nvidia.com/en-us/about-nvidia/careers/university-recruiting/"),
}


def sources(*keys):
    return views.source_links(SOURCES[key] for key in dict.fromkeys(keys))


def card(major):
    escape = views.e
    school_links = " · ".join(views.link("#campus-" + key.lower(), SCHOOLS[key][0]) for key in major["schools"])
    fields = (
        ("What you learn", major["learn"]),
        ("Courses to look for", major["courses"]),
        ("Example project", major["project"]),
        ("Job directions", major["jobs"]),
        ("Employers to explore", major["employers"]),
    )
    entries = "".join(f"<dt>{escape(title)}</dt><dd>{escape(body)}</dd>" for title, body in fields)
    campus_note = f'<p>{escape(major["campus_note"])}</p>' if major.get("campus_note") else ""
    preview = STARTING_MAJORS.get(major["id"])
    preview_html = f'<span class="major-preview">{escape(preview)}</span>' if preview else ""
    return f"""<details class="major-card">
    <summary>{escape(major["title"])}{preview_html}</summary>
    <div id="{escape(major["id"])}" class="major-card-body">
    <p class="major-campus-links"><strong>Campus index</strong> {school_links}</p>{campus_note}
    <dl>{entries}</dl>{sources(*major["sources"])}
    </div></details>"""


def major_options():
    starting_cards = "".join(card(CATALOG[key]) for key in STARTING_MAJORS)
    related = "".join(
        f'<details class="major-card major-group"><summary>{views.e(title)}</summary>'
        f'<div id="{anchor}" class="major-card-body">'
        + "".join(card(CATALOG[key]) for key in keys) + "</div></details>"
        for anchor, title, keys in RELATED_GROUPS
    )
    return f"""<section class="panel" id="core"><h2>Majors to compare first</h2>
    <p>Pick a couple of majors that sound interesting. Each card has example classes, a project, jobs, and schools that offer the program.</p>
    {starting_cards}</section>
    <section class="panel" id="specialties"><h2>More majors in these fields</h2>
    {related}</section>"""


def campus_index():
    rows = []
    for key, (name, city, report, source) in SCHOOLS.items():
        programs = []
        for major_id in REPORT_MAJORS:
            major = CATALOG[major_id]
            if key in major["schools"]:
                name_on_campus = major.get("campus_labels", {}).get(key, major["title"])
                programs.append(f'<li>{views.link("#" + major_id, name_on_campus)}</li>')
        campus_note = ""
        if key == "KSU":
            campus_note = "<p>Interested in robotics and automation at Kansas State? See the Robotics and Autonomous Systems BS in Salina.</p>" + sources("ksu-salina-robotics", "ksu-robotics-catalog")
        rows.append(f"""<details class="major-card">
        <summary>{views.e(name)} · {views.e(city)}</summary>
        <div id="campus-{key.lower()}" class="major-card-body">
        <p>{views.link(f"/library/{report}.html", "Full campus planning report")}</p>
        <ul class="major-campus-programs">{"".join(programs)}</ul>{campus_note}{sources(source)}
        </div></details>""")
    return """<section id="schools" class="panel"><h2>Find majors by school</h2>
    <p>Open a school to see which majors in this report it offers. Its catalog lists the exact degree name and campus, including Lincoln or Omaha at Nebraska and West Lafayette or Indianapolis at Purdue.</p>""" + "".join(rows) + "</section>"


def page():
    top = views.heading("STEM majors at your ten colleges",
                        "Compare degrees in computing, electronics, electrical engineering, mechanical engineering, and robotics.",
                        views.link("/questionnaire/majors/questions", "Open the questionnaire", "button"))
    report = (DIRECTORY / "report_sections.html").read_text(encoding="utf-8")
    report = report.replace("<!-- major options -->", major_options()).replace("<!-- campus index -->", campus_index())
    priorities = views.link(question_url(PRIORITY_START), "Revisit your first and backup choices")
    report = report.replace("<!-- revisit priorities -->", priorities)
    footer = '<p class="actions">' + views.link("/questionnaire/majors/questions", "Open the questionnaire", "button") + "</p>"
    return top + '<div class="major-report">' + report + footer + "</div>"
