"""OS URL-scheme handoff from the default browser to the waiting CLI."""

import getpass
import json
import os
import secrets
import select
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlencode

from .client import BASE, HOME, ElearnError, _post, decode_handoff, save_token

# Must be the official app's scheme: Moodle's forcedurlscheme setting (default
# "moodlemobile") overrides the urlscheme parameter sent in the launch URL.
SCHEME = "moodlemobile"
# Moodle's ID for "Connexion avec Google @estin.dz" (tool_mobile_get_public_config).
# Like the phone app, go straight to Google: Moodle's own login page stops on an
# "already authenticated" notice when the browser has a session.
GOOGLE_ISSUER_ID = 1
PENDING = HOME / "handoff.json"
# A callback the browser delivered while no CLI was listening, kept only long
# enough for a manual login to collect it.
FALLBACK = HOME / "callback.json"


def launch_url(passport: str) -> str:
    return BASE + "/admin/tool/mobile/launch.php?" + urlencode(
        {"service": "moodle_mobile_app", "passport": passport, "urlscheme": SCHEME,
         "oauthsso": GOOGLE_ISSUER_ID}
    )


def _validated_token(callback_url: str, passport: str) -> str:
    """Accept a callback only when both the passport and the school API agree."""
    token = decode_handoff(callback_url, passport)
    info = _post("core_webservice_get_site_info", token=token)
    if not isinstance(info, dict) or not info.get("userid"):
        raise ElearnError("Moodle did not confirm the signed-in account.")
    return token


def register_windows_handler() -> None:
    if sys.platform != "win32":
        raise ElearnError("Default-browser handoff currently supports Windows only.")
    import winreg

    key = rf"Software\Classes\{SCHEME}"
    command = f'"{sys.executable}" -m estin_elearn.handoff "%1"'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key + r"\shell\open\command") as existing:
            previous, _ = winreg.QueryValueEx(existing, "")
            # Our own entry from another Python or virtual environment may be replaced.
            if previous != command and "-m estin_elearn.handoff" not in previous:
                raise ElearnError("The local sign-in URL handler is registered to another program; cannot replace it.")
    except FileNotFoundError:
        pass
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as root:
        winreg.SetValueEx(root, "", 0, winreg.REG_SZ, "URL:ESTIN Elearn local sign-in")
        winreg.SetValueEx(root, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + r"\shell\open\command") as handler:
        winreg.SetValueEx(handler, "", 0, winreg.REG_SZ, command)


def linux_desktop_entry(executable: str) -> str:
    """Desktop Entry Exec uses field codes, not shell quoting."""
    escaped = executable.replace("\\", "\\\\\\\\")
    for character in ('"', '`'):
        escaped = escaped.replace(character, "\\" + character)
    escaped = escaped.replace("$", "\\\\$")
    escaped = escaped.replace("%", "%%")
    return ("[Desktop Entry]\nType=Application\nName=ESTIN Elearn Auth\n"
            f'Exec="{escaped}" -m estin_elearn.handoff %u\n'
            "Terminal=false\nNoDisplay=true\nMimeType=x-scheme-handler/moodlemobile;\n")


def register_linux_handler() -> None:
    """Register a per-user URL handler via XDG, without changing the HTTP browser."""
    if not shutil.which("xdg-mime"):
        raise ElearnError("Linux desktop login requires xdg-mime (xdg-utils).")
    mime = f"x-scheme-handler/{SCHEME}"
    name = "estin-elearn-auth.desktop"
    try:
        current = subprocess.run(["xdg-mime", "query", "default", mime],
                                 capture_output=True, text=True, timeout=10)
        if current.returncode == 0 and current.stdout.strip() not in ("", name):
            raise ElearnError("The local sign-in scheme is already owned by another application.")
        applications = Path(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))) / "applications"
        applications.mkdir(parents=True, exist_ok=True)
        desktop = applications / name
        entry = linux_desktop_entry(sys.executable)
        if desktop.exists() and "-m estin_elearn.handoff" not in desktop.read_text(encoding="utf-8"):
            raise ElearnError("An existing ESTIN Elearn desktop handler differs from this installation; cannot replace it.")
        desktop.write_text(entry, encoding="utf-8")
        subprocess.run(["xdg-mime", "default", name, mime], capture_output=True, check=True, timeout=10)
        check = subprocess.run(["xdg-mime", "query", "default", mime],
                               capture_output=True, text=True, timeout=10)
        if check.returncode != 0 or check.stdout.strip() != name:
            raise ElearnError("Linux desktop did not activate the ESTIN Elearn URL handler.")
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ElearnError("Could not register the Linux desktop URL handler. Check xdg-utils and your desktop session.") from exc


def register_default_handler() -> None:
    if sys.platform == "win32":
        register_windows_handler()
    elif sys.platform.startswith("linux"):
        register_linux_handler()
    else:
        raise ElearnError("Default-browser login is currently supported on Windows and Linux desktops.")


def login_default_browser() -> None:
    register_default_handler()
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    passport = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        state = {"port": listener.getsockname()[1], "nonce": nonce, "passport": passport}
        # Data written here cannot itself log in; the callback must also match passport.
        with open(PENDING, "w", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
            json.dump(state, handle)
        url = launch_url(passport)
        try:
            if not webbrowser.open(url):
                raise ElearnError("Could not open your default browser.")
            print("Complete sign-in in your default browser. If prompted, allow it to open ESTIN Elearn. Waiting up to 5 minutes (Ctrl+C cancels)...", file=sys.stderr)
            deadline = time.monotonic() + 300
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ElearnError("Sign-in timed out; no token was saved. Check whether Moodle loaded and your browser offered to open ESTIN Elearn. If it cannot, run 'estin-elearn login --manual'.")
                if select.select([listener], [], [], min(remaining, 0.25))[0]:
                    connection, _ = listener.accept()
                    break
            with connection:
                connection.settimeout(10)
                message = connection.recv(8192).decode("utf-8")
            received_nonce, _, callback_url = message.partition("\n")
            if received_nonce != nonce:
                raise ElearnError("Invalid local sign-in handoff.")
            token = _validated_token(callback_url, passport)
            save_token(token)
        finally:
            PENDING.unlink(missing_ok=True)
            FALLBACK.unlink(missing_ok=True)


def login_manual(timeout: float = 300) -> None:
    """Fallback when the browser cannot hand the callback to the OS handler.

    The launch address is printed instead of opened, because opening it in a
    browser that cannot reach ESTIN is what fails for some users. The browser
    can still deliver the callback through the registered handler; the waiting
    login collects it from disk. Otherwise the user pastes the address that the
    browser shows, hidden, and it is checked against this request's passport.
    """
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    passport = secrets.token_urlsafe(32)
    # No port: if the OS handler fires it cannot reach a CLI socket, so it
    # stores the callback for this passport instead.
    with open(PENDING, "w", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
        json.dump({"passport": passport, "nonce": secrets.token_urlsafe(32)}, handle)
    try:
        print("Open this address in the browser where ESTIN is already signed in:", file=sys.stderr)
        print(launch_url(passport), file=sys.stderr)
        print("If the browser ends on a moodlemobile:// address, copy it. If it just offers to open", file=sys.stderr)
        print("ESTIN Elearn, accept that and leave the address blank. Nothing pasted is echoed.", file=sys.stderr)
        pasted = getpass.getpass("Callback address (hidden, Enter to wait for the browser): ").strip()
        if pasted:
            token = _validated_token(pasted, passport)
        else:
            print("Waiting up to 5 minutes for the browser callback (Ctrl+C cancels)...", file=sys.stderr)
            deadline = time.monotonic() + timeout
            while True:
                stored = _stored_callback(passport)
                if stored:
                    token = _validated_token(stored, passport)
                    break
                if time.monotonic() >= deadline:
                    raise ElearnError("No callback arrived; no token was saved. Check that ESTIN loads in this browser and retry.")
                time.sleep(0.25)
        save_token(token)
    finally:
        PENDING.unlink(missing_ok=True)
        FALLBACK.unlink(missing_ok=True)


def _stored_callback(passport: str) -> str | None:
    try:
        data = json.loads(FALLBACK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("passport") != passport:
        return None
    url = data.get("url")
    return url if isinstance(url, str) and url else None


def receive_callback(url: str) -> None:
    """Called by the OS URI registration, in a separate short-lived process."""
    if not url.lower().startswith(SCHEME + "://token="):
        return
    try:
        state = json.loads(PENDING.read_text(encoding="utf-8"))
        passport = state["passport"]
    except (OSError, ValueError, KeyError):
        return  # Without the request's passport this callback cannot be bound.
    try:
        with socket.create_connection(("127.0.0.1", int(state["port"])), timeout=5) as connection:
            connection.sendall((state["nonce"] + "\n" + url).encode("utf-8"))
        return
    except (OSError, ValueError, KeyError):
        pass
    # No CLI was listening (a manual login does not open a socket). Keep the
    # callback so that login can collect it, then delete it after use.
    try:
        with open(FALLBACK, "w", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
            json.dump({"passport": passport, "url": url}, handle)
    except OSError:
        pass  # Never echo a credential-bearing URL in an error message.


if __name__ == "__main__" and len(sys.argv) == 2:
    receive_callback(sys.argv[1])
