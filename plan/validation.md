# Run and validate College Journey

## Codex Cloud

In this workspace the project is at `/workspace/CollegePlanning`. In a fresh workspace, clone the repository first. A fresh clone only includes plans once they have been pushed to the selected branch.

Run these commands from the repository root. Python 3.11 or later is sufficient.

```bash
python3 --version
python3 -m unittest discover -s tests -v
python3 -m college_planner
```

Leave the server terminal running. In the **cloud desktop browser**, visit http://127.0.0.1:8765/ or ask Codex to open the app in the cloud desktop. If already running, skip startup. From another workspace terminal check availability with the following command.

```bash
curl -fsS http://127.0.0.1:8765/health
```

Expect `college-journey`. If the workspace stops, restart the server on resume.

## VS Code or GitHub Codespaces

Open the remote workspace in VS Code desktop. Run the same commands from the repository root. In **Ports**, forward remote port 8765 to local port 8765 privately. Open http://127.0.0.1:8765/ on your computer. If VS Code assigns another port, change the local port to match the remote one. If 8765 is occupied, use `python3 -m college_planner --port 8877` and use 8877 everywhere, including the stop command.

The app checks the Host and Origin headers. A browser-only HTTPS forwarded URL can fail these checks. Use a browser inside the remote desktop or a local TCP forward. Keep the port private.

## Manual checks

- Create a fictional parent account and student profile. Verify the dashboard opens.
- Invite a student in a separate browser profile. Confirm a draft stays private until published, then verify the parent sees the update.
- Add a dated application and verify it appears in the dashboard for the relevant period.
- Enter an annual cost of $30,000 and a $5,000 grant. Verify $25,000 net cost, then sign back in and confirm the saved record.

Stop from another terminal in the project root with `python3 -m college_planner --stop`. The ignored `data/` directory contains local records. Keep it out of Git and use fictional records in temporary workspaces.
