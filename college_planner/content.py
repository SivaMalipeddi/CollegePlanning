"""Workflow definitions and reviewed references used throughout the app."""

import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = json.loads((Path(__file__).parent / "questionnaires.json").read_text(encoding="utf-8"))
STAGES = ("High-school freshman/sophomore", "High-school junior", "High-school senior", "Preparing to enroll", "In college", "Preparing to graduate", "Graduate")
STATUSES = ("To explore", "In progress", "Done")
HOUSING = ("Undecided", "Dorm", "Commute", "Off-campus apartment", "Other")

ANSWER_OPTIONS = {
    "parent": {
        "plan": ("Usually finishes familiar tasks independently", "Needs occasional reminders", "Needs guidance through several steps", "It depends"),
        "unclear": ("Asks someone to confirm the step", "Checks the plan and tries again", "Waits for someone to help", "It depends"),
        "supports": ("Talking through the task", "A written plan or checklist", "Watching a demonstration", "A scheduled check-in"),
    },
    "student": {
        "new": ("Watch someone do it", "Read the steps", "Talk it through with someone", "Try it myself first"),
        "stuck": ("Ask someone to confirm", "Check the written directions", "Try another way", "Wait for someone to help"),
        "contact": ("Resident assistant or mentor", "Teacher or advisor", "Roommate or peer", "Family"),
    },
}

PROFILE_FACTS = {
    "parent": {"plan": "Independence with familiar tasks", "unclear": "Response to an unclear step", "supports": "Effective learning supports", "choice": "Self-directed activities", "reading": "Reading and instructions", "dorm": "Family’s first-month goals", "comfort": "Distance from home", "next": "Parent learning priorities", "records": "Accommodations and changes", "aid": "Aid details to verify"},
    "student": {"free": "Student interests", "process": "How the student organizes a task", "repeat": "Activities to explore", "project": "Project experience", "new": "Preferred way to start", "stuck": "How the student gets help", "change": "Handling changes", "team": "Working in groups", "ai": "Experience using AI", "help": "Contacting college instructors", "excited": "Dorm interests", "routine": "Dorm routines", "contact": "Preferred support person", "success": "Student’s first-month goals"},
}

SOURCES = {
    "course": ("Xello course planning", "https://help.xello.world/en-us/Content/Get-Started/Educator/Teaching-Resources/Course-Planner.htm"),
    "icap": ("Missouri career and academic planning", "https://dese.mo.gov/college-career-readiness/school-counseling/individual-student-planning"),
    "liberty": ("Liberty High School counseling and course resources", "https://lhs.wentzville.k12.mo.us/academics/school-counseling-liberty"),
    "act": ("ACT score interpretation", "https://www.act.org/content/act/en/products-and-services/the-act/scores/understanding-your-scores.html"),
    "act_support": ("ACT accommodations", "https://www.act.org/content/act/en/products-and-services/the-act/registration/accommodations.html"),
    "search": ("BigFuture college search", "https://bigfuture.collegeboard.org/plan-for-college/find-your-fit/college-search-step-by-step"),
    "scorecard": ("Federal College Scorecard data", "https://catalog.data.gov/dataset/college-scorecard"),
    "abet": ("ABET accredited program search", "https://www.abet.org/accreditation/find-programs/"),
    "common": ("Common App first-year toolkit", "https://www.commonapp.org/apply/fy-toolkit/"),
    "offers": ("Federal Student Aid offer comparison", "https://studentaid.gov/articles/evaluating-financial-aid-offers/"),
    "fafsa": ("FAFSA application", "https://studentaid.gov/apply-for-aid/fafsa"),
    "css": ("CSS Profile", "https://cssprofile.collegeboard.org/about"),
    "state_aid": ("Missouri grants and scholarships", "https://dhewd.mo.gov/ppc/grants-scholarships"),
    "npc": ("Net Price Calculator Center", "https://collegecost.ed.gov/net-price"),
    "support": ("U.S. Department of Education college disability guide", "https://www.ed.gov/higher-education/students-disabilities-preparing-postsecondary-education"),
    "transition": ("Missouri student transition services", "https://dese.mo.gov/adult-learning-rehabilitation-services/vocational-rehabilitation/youth-services"),
    "handshake": ("Handshake internships and jobs", "https://joinhandshake.com/students/"),
    "nsf": ("NSF undergraduate research", "https://www.nsf.gov/funding/initiatives/reu/students"),
    "onet": ("O*NET career exploration", "https://www.mynextmove.org/find/interests"),
    "bls": ("Occupational Outlook Handbook", "https://www.bls.gov/ooh/"),
    "audit": ("UW–Madison degree audit example", "https://registrar.wisc.edu/dars/"),
    "nace": ("NACE career readiness skills", "https://www.naceweb.org/career-readiness/competencies/career-readiness-defined/"),
}


def fields(*definitions):
    return [(key, label, kind[0] if kind else "text") for key, label, *kind in definitions]


MODULES = {
    "junior": {
        "name": "Junior-year guidance", "group": "Explore & prepare", "record": "Milestone", "mark": "01",
        "intro": "Review credentials, plan senior year, and turn open questions into actions.",
        "guide": "Review grades by term, confirm graduation requirements, check current accommodations, and plan when the student will review tests and course choices with their counselor.",
        "fields": fields(("title", "Milestone"), ("due", "Target date", "date"), ("owner", "Who owns it"), ("notes", "Completion criteria or notes", "area")),
        "sources": ("icap", "act", "act_support"), "keywords": "junior act sat scores credentials testing activities grades counselor timeline",
    },
    "courses": {
        "name": "Courses & majors", "group": "Explore & prepare", "record": "Course or major option", "mark": "02",
        "intro": "Compare classes, check prerequisites, and explore what the work in each major is like.",
        "guide": "Keep high-school graduation credits, college admission preparation, and college credit separate. Compare college majors using a current catalog, required courses, project work, and conditions for entering or changing the major.",
        "fields": fields(("title", "Course or major"), ("term", "Term or catalog year"), ("requirements", "Prerequisites and degree requirements", "area"), ("notes", "Experience to try or question to verify", "area")),
        "sources": ("course", "abet", "onet"), "keywords": "course courses classes minor major majors engineering computer science schedule electives credits prerequisite ap dual",
    },
    "colleges": {
        "name": "College research", "group": "Explore & prepare", "record": "College", "mark": "03",
        "intro": "Compare programs, campus life, internships, outcomes, and support.",
        "guide": "Verify the campus and degree, admission to the major, costs, access to undergraduate labs and recruiting, residential life, and how academic and housing support work. Keep the catalog year and source link with each finding.",
        "fields": fields(("title", "College and campus"), ("program", "Degree or program"), ("cycle", "Entry or catalog year"), ("due", "Visit or research target date", "date"), ("housing", "Housing and campus fit", "area"), ("support", "Disability and academic support", "area"), ("career", "Internships, research and career outcomes", "area"), ("notes", "Admissions, costs to verify or visit notes", "area")),
        "sources": ("search", "scorecard", "abet"), "keywords": "colleges research universities university fit selectivity campus outcomes graduation ranking dorm compare",
    },
    "applications": {
        "name": "Applications", "group": "Apply & decide", "record": "Application task", "mark": "04",
        "intro": "Track application plans, requirements, deadlines, and outcomes by school.",
        "guide": "Check each college’s entry-year deadlines and requirements for the intended program. Track transcripts, recommendations, essays, tests, and when the school confirms receipt. Early Decision usually involves an enrollment commitment.",
        "fields": fields(("title", "Task or application"), ("school", "College and program"), ("plan", "Application plan or requirement"), ("due", "Deadline", "date"), ("notes", "Submission and receipt details", "area")),
        "sources": ("common",), "keywords": "apply application essay recommendation transcript early decision early action regular decision deposit deadline",
    },
    "aid": {
        "name": "Aid & affordability", "group": "Apply & decide", "record": "Annual cost estimate or offer", "mark": "05",
        "intro": "Compare the all-in cost and see which years fit the family budget without borrowing.",
        "guide": "Enter the full annual cost including tuition, fees, housing, food, travel, books and any paid support. Enter grants and scholarships for that year. Loans and work-study stay separate from net cost. Use one record per year and scenario.",
        "fields": fields(("title", "Aid task, annual estimate or offer name"), ("term", "Academic year"), ("due", "Deadline or review date", "date"), ("basis", "Estimate, calculator result or official offer"), ("cost", "All-in annual cost (USD)", "money"), ("grants", "Grants and scholarships (USD)", "money"), ("loans", "Loans offered (USD)", "money"), ("work", "Work-study offered (USD)", "money"), ("notes", "What renews and any award conditions", "area")),
        "sources": ("offers", "fafsa", "css", "npc"), "keywords": "aid financial fafsa css profile price cost loans borrowing debt grants budget offer net work study award" ,
    },
    "scholarships": {
        "name": "Scholarships", "group": "Apply & decide", "record": "Scholarship", "mark": "06",
        "intro": "Save awards with eligibility, deadlines, proof, and renewal conditions.",
        "guide": "Verify eligibility with the sponsor and capture the award year, amount, supporting items, renewal terms, and whether it can be combined with other aid. Count an award in the appropriate aid scenario after confirming its terms.",
        "fields": fields(("title", "Scholarship name"), ("sponsor", "Sponsor"), ("due", "Deadline", "date"), ("amount", "Amount (USD)", "money"), ("notes", "Eligibility, renewal and application steps", "area")),
        "sources": ("state_aid", "offers"), "keywords": "scholarships scholarship merit pell bright flight a+ eligibility renewal grant money",
    },
    "transition": {
        "name": "Dorm & campus support", "group": "Live & progress", "record": "Transition task", "mark": "07",
        "intro": "Plan the first weeks, roommate routines, accessibility requests, and contacts.",
        "guide": "Check separately how to request academic and housing accommodations, how regular advising and tutoring work, and whether additional coaching is available. Practice an everyday routine and decide who the student can ask when plans change.",
        "fields": fields(("title", "Support or transition task"), ("contact", "Office or person"), ("due", "Target date", "date"), ("notes", "Steps, accommodations, cost or practice notes", "area")),
        "sources": ("support", "transition"), "keywords": "dorm roommate disability autism accommodation iep accessibility support aid social housing transition routine scheduling college life",
    },
    "degree": {
        "name": "Degree progress", "group": "Live & progress", "record": "College term or requirement", "mark": "08",
        "intro": "Plan terms, review the official degree audit, and monitor aid renewal.",
        "guide": "Use the university’s official degree audit and advisor to confirm completed and remaining requirements. Check course sequencing and how enrollment or a major change could affect aid, housing, and graduation timing.",
        "fields": fields(("title", "Term or degree requirement"), ("term", "Term"), ("credits", "Credit or audit details"), ("notes", "Requirements, advisor confirmation or renewal conditions", "area")),
        "sources": ("audit", "offers"), "keywords": "degree progress credit degree audit prerequisites registration terms semester classes change major aid renewal",
    },
    "career": {
        "name": "Internships & career", "group": "Graduate & launch", "record": "Career opportunity", "mark": "09",
        "intro": "Track internships, co-ops, research, interviews, and career preparation.",
        "guide": "Use the campus career center and opportunity providers to confirm eligibility, deadlines, duties, interview format, and compensation. Keep examples of projects, teamwork, and technical communication for interviews.",
        "fields": fields(("title", "Opportunity or career task"), ("employer", "Employer, lab or program"), ("due", "Deadline", "date"), ("pay", "Pay or stipend details"), ("notes", "Eligibility, application steps or interview notes", "area")),
        "sources": ("handshake", "nsf", "nace", "bls"), "keywords": "internship internships co-op research career careers interview job jobs skills portfolio resume work employer",
    },
    "graduation": {
        "name": "Graduation", "group": "Graduate & launch", "record": "Graduation milestone", "mark": "10",
        "intro": "Confirm degree completion and organize the move into work or further study.",
        "guide": "Confirm final audit, capstone, graduation application, and deadlines with the registrar. Gather references, résumé examples, and next-step applications, then archive an overview of the journey.",
        "fields": fields(("title", "Graduation or next-step task"), ("due", "Target date", "date"), ("owner", "Advisor, office or owner"), ("notes", "Evidence of completion or next steps", "area")),
        "sources": ("audit", "nace"), "keywords": "graduation graduate registrar commencement degree audit graduate school final capstone job transition",
    },
}

GUIDES = (
    ("How U.S. college planning works", "Explore majors and colleges as a junior, prepare applications and aid in senior year, then compare offers before committing. Confirm each institution’s application and housing dates. The student should have access to their own activity, support, and career records as they move into college.", ("search", "common", "offers")),
    ("What an aid offer means", "Compare all-in costs for the same year and housing arrangement. Subtract grants and scholarships. Check renewal, stacking, and assumptions for each year. Loans must be repaid and work-study is pay earned over time.", ("offers", "fafsa", "css", "npc")),
    ("Moving from an IEP to college support", "The student typically initiates a college accommodation request. An IEP may help describe useful supports. The college explains its documentation and approval process for academic and housing requests. Ask about coaching or check-ins, the availability of each service, and fees.", ("support", "transition")),
    ("Exploring careers while preparing for college", "Start with activities a student chooses, projects they can describe, the work tasks they want to try, and how they learn. Use occupational profiles and projects to test that interest. Revisit the student’s response and observations before turning exploration into a major decision.", ("onet", "bls", "nace")),
)


def search_guides(query):
    words = set(re.findall(r"[a-z0-9]{3,}", query.lower())) - {"the", "for", "and", "how", "what", "can", "use", "with", "college", "student"}
    matches = []
    for item in MODULES.values():
        score = len(words & set(item["keywords"].split()))
        if score:
            matches.append((score, item["name"], item["guide"], item["sources"]))
    matches.sort(reverse=True)
    return [(title, text, refs) for _, title, text, refs in matches[:5]]

CHECKLISTS = {
    "junior": ("Review the student’s transcript, GPA scale, and testing history", "Confirm graduation credits and the next course selection window", "Review ACT accommodations, test dates, and practice priorities", "Document activities and choose a project or summer exploration", "Review the timeline with the school counselor"),
    "courses": ("Check graduation requirements against completed courses and credits", "Compare two possible senior-year schedules and their prerequisites", "Compare required courses and project work for each possible major", "Confirm AP, dual credit and transfer rules with the receiving college"),
    "colleges": ("Identify colleges with the intended program and housing option", "Confirm admission to the program, switching requirements and accreditation", "Verify dorm life, accommodations, research, co-ops and recruiting", "Visit campuses and compare notes with the student"),
    "applications": ("Confirm each college’s application portal and submission deadline", "Review Common App profile and activities where accepted", "Request transcript, counselor materials and recommendations", "Review essays, supplements, testing and fee or waiver requirements", "Submit, check portal receipt, and track decisions and deposits"),
    "aid": ("Check the entry-year FAFSA opening and federal, state and college deadlines", "Confirm FAFSA contributors and create StudentAid.gov accounts", "Check CSS Profile and college-specific aid forms", "Enter a residential net price estimate for each college", "Review FAFSA Submission Summary, verification requests, and published aid offers", "Compare grants and renewals over all attendance years before committing"),
    "scholarships": ("Find institution, department, state and local awards", "Check entry-year eligibility and separate application deadlines", "Request references or documents and submit the applications", "Record award notification, stacking rules and renewal terms"),
    "transition": ("Confirm enrollment, housing application, and dorm deadlines", "Meet with accessibility services about academic and housing support", "Complete orientation, placement and course registration", "Practice the first-week route, dorm routines and whom to contact", "Schedule a first-month review of academics, support and daily life"),
    "degree": ("Review the official degree audit and the plan with an advisor", "Verify prerequisites and register for the next term", "Check aid renewal conditions, enrollment level and actual expenses", "Check workload, use of supports, and possible program changes"),
    "career": ("Meet the career center and create a résumé and project portfolio", "Find eligible internships, co-ops and research opportunities", "Practice interviews, request references and track applications", "Review offers, accommodations, travel, and schedule implications"),
    "graduation": ("Confirm final requirements and graduation application deadline", "Complete capstone, degree audit and any remaining advisor actions", "Prepare references, portfolio and first job or graduate school applications", "Confirm the transition plan and archive the student’s records"),
}

STAGE_FOCUS = {
    STAGES[0]: (("profile", "Complete the student profile"), ("courses", "Review the next course choices"), ("career", "Try one interest-based activity")),
    STAGES[1]: (("junior", "Review current credentials and test evidence"), ("courses", "Plan senior courses and check requirements"), ("colleges", "Explore candidate programs and campus visits")),
    STAGES[2]: (("applications", "Check Common App and college-specific deadlines"), ("aid", "Check entry-year FAFSA and CSS Profile requirements"), ("scholarships", "Review scholarship deadlines and eligibility")),
    STAGES[3]: (("aid", "Compare actual award offers before committing"), ("transition", "Confirm housing, accessibility and orientation"), ("applications", "Confirm decision, deposit and final transcript")),
    STAGES[4]: (("degree", "Review courses, degree audit and aid renewal"), ("transition", "Review campus routines and support"), ("career", "Plan internship, research or co-op applications")),
    STAGES[5]: (("graduation", "Confirm the final audit and graduation application"), ("career", "Prepare first job or graduate school applications"), ("degree", "Check remaining degree requirements")),
    STAGES[6]: (("career", "Track applications and offers"), ("graduation", "Keep final records and next steps together"), ("profile", "Update contact and career preferences")),
}

REPORT_FILES = {
    "research": ("Research and full-journey roadmap", "Harsha_College_Journey_Research_and_Roadmap.html"),
    "design": ("Initial app development plan", "Harsha_College_Planning_App_Plan.html"),
    "intake": ("Original intake and parent guide", "Harsha_College_Planning_Intake.html"),
}

PROFILE_REPORT_FILES = {
    "stem-shortlist-reviewed.html": ("Harsha’s revised shortlist — degrees, careers and four-year costs", "stem-shortlist-reviewed.html"),
    "independent-stem-review.html": ("Independent AI review of the STEM shortlist", "independent-stem-review.html"),
    "stem-assessment-2026.html": ("Original STEM assessment and 87 questionnaire answers, December 2026", "stem-assessment-2026.html"),
    "stem-project-trials.html": ("Four project trials — student worksheet", "stem-project-trials.html"),
    "missouri-st.html": ("Missouri S&T detailed college report", "missouri-st.html"),
    "kansas-state.html": ("Kansas State University detailed college report", "kansas-state.html"),
    "mizzou.html": ("University of Missouri detailed college report", "mizzou.html"),
    "university-kansas.html": ("University of Kansas detailed college report", "university-kansas.html"),
    "umkc.html": ("UMKC detailed college report", "umkc.html"),
    "iowa-state.html": ("Iowa State University detailed college report", "iowa-state.html"),
    "siu-edwardsville.html": ("SIU Edwardsville detailed college report", "siu-edwardsville.html"),
    "nebraska-lincoln.html": ("University of Nebraska–Lincoln detailed college report", "nebraska-lincoln.html"),
    "university-iowa.html": ("University of Iowa detailed college report", "university-iowa.html"),
    "purdue-west-lafayette.html": ("Purdue West Lafayette detailed college report", "purdue-west-lafayette.html"),
    "stem-pathways": ("STEM majors and Midwest college shortlist", "stem-pathways.html"),
}
