"""Start the local web application from the project folder."""

import argparse
import errno
from getpass import GetPassWarning, getpass
import json
import secrets
import sys
from urllib.request import Request, urlopen
import warnings
import webbrowser

from .server import LocalApp
from .store import DATA, InputError, add_family_account, initialize, reset_family_password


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
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--stop", action="store_true", help="Stop the running College Journey server.")
    action.add_argument("--add-family-account", choices=("parent", "student"), help="Add a local account to Harsha’s profile.")
    action.add_argument("--reset-family-password", choices=("parent", "student"), help="Reset a password privately from this computer.")
    args = parser.parse_args()
    if args.add_family_account or args.reset_family_password:
        try:
            if args.add_family_account:
                name = input("Display name: ")
                username = input("Username: ")
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                password = getpass("New password: ")
                if password != getpass("Confirm new password: "):
                    raise InputError("The passwords did not match.")
            initialize()
            if args.reset_family_password:
                username = reset_family_password(args.reset_family_password, password)
                write_console(f"Password changed. Sign in as {username}.")
            else:
                add_family_account(username, name, password, args.add_family_account)
                write_console("Family account added. Open College Journey and sign in.")
        except InputError as exc:
            write_console(str(exc), error=True)
            return 1
        except (GetPassWarning, EOFError):
            write_console("Open an interactive terminal to enter a password privately.", error=True)
            return 1
        return 0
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
        if args.open and (exc.errno == errno.EADDRINUSE or getattr(exc, "winerror", None) in (10013, 10048)):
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
