"""Start the local web application from the project folder."""

import argparse
import errno
import json
import secrets
import sys
from urllib.request import Request, urlopen
import webbrowser

from .server import LocalApp
from .store import DATA


def write_console(message, *, error=False):
    stream = sys.stderr if error else sys.stdout
    if stream is not None:
        print(message, file=stream, flush=True)


def stop(address, runtime_file):
    if not runtime_file.is_file():
        write_console("College Journey is stopped.")
        return 0
    try:
        state = json.loads(runtime_file.read_text(encoding="utf-8"))
        request = Request(address + "_stop", data=b"", method="POST",
                          headers={"Authorization": "Bearer " + state["token"]})
        with urlopen(request, timeout=4) as response:
            response.read()
    except (OSError, ValueError, KeyError):
        write_console("The running College Journey server could not be verified or reached.", error=True)
        return 1
    write_console("College Journey has stopped.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Run College Journey on this computer.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the workspace in the default browser.")
    parser.add_argument("--stop", action="store_true", help="Stop the running College Journey server.")
    args = parser.parse_args()
    port = args.port
    if not 1 <= port <= 65535:
        parser.error("choose a port between 1 and 65535")
    address = f"http://127.0.0.1:{port}/"
    runtime_file = DATA / f"server-{port}.json"
    if args.stop:
        return stop(address, runtime_file)
    try:
        application = LocalApp(port)
    except OSError as exc:
        if args.open and (exc.errno == errno.EADDRINUSE or getattr(exc, "winerror", None) == 10048):
            try:
                with urlopen(address + "health", timeout=2) as response:
                    if response.read() == b"college-journey":
                        webbrowser.open(address)
                        return 0
            except OSError:
                pass
        raise
    with application:
        application.stop_token = secrets.token_urlsafe(32)
        temporary = runtime_file.with_suffix(".tmp")
        temporary.write_text(json.dumps({"token": application.stop_token}), encoding="utf-8")
        temporary.replace(runtime_file)
        try:
            if args.open:
                webbrowser.open(address)
            write_console(f"College Journey is available at {address}")
            application.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            runtime_file.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
