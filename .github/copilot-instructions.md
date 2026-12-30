# College Journey repository guidance

## Build and run

- Requires Python 3.11 or newer. The application uses only the Python standard library; there is no package manifest or dependency installation step.
- From the repository root, start and open the local app with `python -m college_planner --open`.
- Stop it with `python -m college_planner --stop`.
- Use `python -m college_planner --port 8877 --open` when 8765 is occupied. Stop that instance with `python -m college_planner --port 8877 --stop`.
- Windows launch scripts use `pythonw.exe`; `Start_College_Planning.vbs` opens the app and `Stop_College_Planning.vbs` stops it.
- Account setup is interactive: `python -m college_planner --add-family-account parent` or `--add-family-account student`. Reset a password with `python -m college_planner --reset-family-password parent` or `--reset-family-password student`.
- Check server readiness with `python -m college_planner --open` (or an already-running server) and `curl -fsS http://127.0.0.1:8765/health`; the expected response is `college-journey`.

## Tests and lint

- Run the full suite from the repository root with `python -m unittest discover -s tests -v`.
- Run one test by fully qualified unittest name, for example:
  `python -m unittest tests.test_journey.JourneyTest.test_profile_lifecycle_and_guidance -v`
- The test module uses temporary SQLite databases and synthetic profile/report data. Preserve that isolation; do not run tests against `data/college_planning.sqlite3`.
- There is no configured lint or formatting command in this repository.

## Architecture

- `college_planner/__main__.py` is the CLI entry point. It starts `LocalApp`, writes `data/server-<port>.json`, opens the browser, and handles stop/account commands.
- `college_planner/server.py` contains the loopback `ThreadingHTTPServer`, route dispatch, authentication, CSRF/form handling, GET/POST handlers, and security headers. The server only accepts `127.0.0.1`/`localhost` hosts and is intentionally local.
- `college_planner/store.py` owns SQLite initialization and all profile/account/session/draft/submission/record/report access. `data/college_planning.sqlite3` is the shared runtime database. Schema setup is embedded in `SCHEMA`; use `database(write=True)` for transactions that change data.
- `college_planner/views.py` renders server-side HTML as Python strings and helpers. `college_planner/style.css` supplies the UI. There is no frontend framework or build step.
- `college_planner/content.py` centralizes workflow module definitions, stages, statuses, questionnaire data loaded from `questionnaires.json`, source links, checklists, guidance, and stage-specific priorities.
- `college_planner/major_explorer.py` implements the shared STEM-major draft, question navigation, choice validation, and JSON response export. `college_planner/major_research.py` renders the researched majors and campus index from `major_exploration/`.
- `data/profiles/<profile-id>/` contains private seed data and reports; `data/profiles/harsha/` is the seeded profile layout. Runtime data and private profile material are ignored by Git and must not be copied into tests or commits.

## Repository-specific conventions

- Keep runtime behavior scoped to the signed-in account's `profile_id`. In new queries and mutations, include profile ownership checks rather than selecting or updating by record ID alone.
- The profile has separate parent and student submissions and private drafts. Use `drafts` for unpublished answers and `submissions` for published, role-attributed answers. The major exploration draft is shared by both family accounts until the student submits the response.
- JSON objects stored in SQLite text columns use `store.encode()` and `store.decode()` (UTF-8, `ensure_ascii=False`). Preserve existing JSON shapes and add version checks when changing export or import formats.
- Static workflow keys are defined in `content.MODULES`, `content.QUESTIONS`, and `major_explorer.QUESTIONS`. Add or rename keys consistently in route dispatch, views, checklists, and tests; module field definitions are also centralized in `content.py`.
- Form POSTs must pass local Origin/SameSite/CSRF checks in `Handler.read_form()`. Preserve `store.InputError` for user-actionable validation and return it through the existing route-specific form page rather than exposing raw exceptions.
- HTML is generated and escaped in `views.py`. Use `views.e()`, `views.field()`, `views.form()`, and `views.url()` instead of concatenating unescaped database or form values.
- Profile and major report access must remain private to the matching profile. `profile_report_files()` and library routes resolve only the active profile's files.
- Tests start `LocalApp(0)` on a temporary database and patch `store.DATABASE`, `store.SEED_FILE`, and `store.HARSHA_DATA`. When adding a route or behavior, follow the existing `JourneyTest.request()` browser/session pattern and assert profile isolation and local security headers.
