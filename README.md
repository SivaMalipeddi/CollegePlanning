# College Journey

College Journey is a private Windows application for managing U.S. college planning from high school through graduation. It uses a Python local server and SQLite. The application, reports, and database live in this folder.

## Open the app

1. Double-click `Start_College_Planning.vbs`, then open [College Journey](http://127.0.0.1:8765/) if the browser does not open automatically.
2. Double-click `Stop_College_Planning.vbs` to stop the local server. Your records remain in SQLite.

Python 3.11 or newer must be on your path. There are no packages to install. The equivalent terminal commands are `python -m college_planner --open` and `python -m college_planner --stop`. You can run the automated checks with `python -m unittest discover -s tests -v`.

Sign in with an existing parent or student account. From an interactive terminal in this folder, run `python -m college_planner --add-family-account student` or `python -m college_planner --add-family-account parent` to add the corresponding family role to Harsha’s profile. The command prompts for a username and password. A fresh workspace needs Harsha’s private `data/profiles/harsha/seed.json` or a restored database.

To recover access, run `python -m college_planner --reset-family-password parent` (or use `student` for Harsha’s own account). Enter the new password twice at the hidden prompts. The reset signs out existing sessions for that account and prints the username to use on the sign-in page.

## Private profile files

Store source material and reports under `data/profiles/<profile-id>/`. Harsha’s folder uses `harsha` as its ID, with `seed.json` for the starting profile and `reports/` for completed research. The shared SQLite database in `data/` keeps profile edits, accounts, and planning records. A future profile can use the same directory layout and a corresponding database profile and account mapping.

## Use the workspace

- **Overview** uses the student’s stage and the dated records to show immediate and quarterly priorities.
- **Reading & English** at `/act` tracks first submissions, official ACT scores, practice skills and recommended exercises. Use **Log Reading work** or **Log English work** for a new practice set, full scored section or official result. Use a test's own scale table for full sections. Expand a session to review details. Manual results can be edited. Archive and restore are available for both manual and imported results.
- On Harsha's **Reading** tab, open **Import a reading backup** and choose the JSON from **Save a copy** in the standalone tutorial. Rounds 1 and 2 include submitted passages. Rounds 3 and 4 include only reviewed passages. Round 4 shows corrections after clues separately from first scores and excludes guided passages and uncertain prior exposure from setting comparisons. After reviewing more passages, save a new copy and import it. Each passage counts once, and conflicting submissions are rejected. Import stores summaries in SQLite without copying the tutorial's private reflections, raw answers or notes. The browser tutorial and paper booklet do not sync automatically. Keep the original files in the private profile folder.
- Setting comparisons include fresh, unaided independent and supervised practice only. Round 1, repeats, assisted work and ambiguous settings stay outside that comparison. Both family roles see the same sessions for their own profile. Profile exports include these records and any manually entered shared notes.
- **Questionnaire** is specific to the signed-in role, saves work one question at a time, and can import the relevant portion of an export from the original intake into the draft. **Update shared profile** publishes the answers with their respondent, and guidance modules reflect the new profile version.
- **Explore STEM majors**, under **Questionnaire**, opens the ten-school majors report and Harsha’s shared exploration questionnaire. Either family account can resume the draft. Harsha can choose when to submit. Both accounts can download the latest submission from **Student profile**. The file is saved at `data/profiles/harsha/responses/stem-major-exploration.json`.
- **Guidance modules** cover junior guidance, courses and majors, colleges, Common App and other application steps, FAFSA and CSS Profile, scholarships, dorms and support, degree progress, internships, and graduation. Add records manually or add the built-in checklists. The record editor stores dates, sources, and status. Aid records calculate annual costs after grants and scholarships.
- **Guidance library** contains Harsha’s STEM college shortlist, earlier research, searchable local guides, and profile-based snapshots. The shared profile export is JSON. For a complete backup, stop the app and copy the `data` folder and any earlier private planning files kept in the project root. Restore them into a stopped copy of the application.

The workspace tracks requirements and links to official portals. FAFSA, Common App, college, and scholarship submissions take place on the institution’s site. Keep the `data` folder and private source files off shared drives and out of source control unless you intend to share them.
