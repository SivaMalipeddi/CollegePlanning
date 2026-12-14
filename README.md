# College Journey

College Journey is a private Windows application for managing U.S. college planning from high school through graduation. It uses a Python local server and SQLite. The application, reports, and database live in this folder.

## Open the app

1. Double-click `Start_College_Planning.vbs`, then open [College Journey](http://127.0.0.1:8765/) if the browser does not open automatically.
2. Double-click `Stop_College_Planning.vbs` to stop the local server. Your records remain in SQLite.

Python 3.11 or newer must be on your path. There are no packages to install. The equivalent terminal commands are `python -m college_planner --open` and `python -m college_planner --stop`. You can run the automated checks with `python -m unittest discover -s tests -v`.

On the sign-in screen, choose **Create a local account** to start a blank student profile. If you bring over the private starting data, you can choose **Set up Harsha’s workspace** to create the first account with the reviewed details. Select the parent or student role and choose a password. To connect the second account, open **Student profile**, create a one-time family invitation, and use the code from a separate browser profile or after signing out. New profiles are isolated from one another.

## Use the workspace

- **Overview** uses the student’s stage and the dated records to show immediate and quarterly priorities.
- **Questionnaire** is specific to the signed-in role, saves work one question at a time, and can import the relevant portion of an export from the original intake into the draft. **Update shared profile** publishes the answers with their respondent, and guidance modules reflect the new profile version.
- **Guidance modules** cover junior guidance, courses and majors, colleges, Common App and other application steps, FAFSA and CSS Profile, scholarships, dorms and support, degree progress, internships, and graduation. Add records manually or add the built-in checklists. The record editor stores dates, sources, and status. Aid records calculate annual costs after grants and scholarships.
- **Guidance library** contains the original research for Harsha’s workspace, searchable local guides, and profile-based snapshots. Use the CLI session for new research and add the reviewed content to the application. The shared profile export is JSON. For a complete application backup, stop the app and copy the `data` folder. Restore it into a stopped copy of the application.

The workspace tracks requirements and links to official portals. FAFSA, Common App, college, and scholarship submissions take place on the institution’s site. Keep the `data` folder and private source files off shared drives and out of source control unless you intend to share them.
