"""OS URL-scheme handoff from the default browser to the waiting CLI."""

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

SCHEME = "estinelearn"
PENDING = HOME / "handoff.json"


def register_windows_handler() -> None:
    if sys.platform != "win32":
        raise ElearnError("Default-browser handoff currently supports Windows only.")
    import winreg

    key = rf"Software\Classes\{SCHEME}"
    command = f'"{sys.executable}" -m estin_elearn.handoff "%1"'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key + r"\shell\open\command") as existing:
            previous, _ = winreg.QueryValueEx(existing, "")
            if previous != command:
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
            "Terminal=false\nNoDisplay=true\nMimeType=x-scheme-handler/estinelearn;\n")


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
        if desktop.exists() and desktop.read_text(encoding="utf-8") != entry:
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
        state = {"port": listener.getsockname()[1], "nonce": nonce}
        # Data written here cannot itself log in; the callback must also match passport.
        with open(PENDING, "w", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
            json.dump(state, handle)
        url = BASE + "/admin/tool/mobile/launch.php?" + urlencode(
            {"service": "moodle_mobile_app", "passport": passport, "urlscheme": SCHEME}
        )
        try:
            if not webbrowser.open(url):
                raise ElearnError("Could not open your default browser.")
            print("Complete sign-in in your default browser. If prompted, allow it to open ESTIN Elearn. Waiting up to 5 minutes (Ctrl+C cancels)...", file=sys.stderr)
            deadline = time.monotonic() + 300
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ElearnError("Sign-in timed out; no token was saved. Check whether Moodle loaded and your browser offered to open ESTIN Elearn.")
                if select.select([listener], [], [], min(remaining, 0.25))[0]:
                    connection, _ = listener.accept()
                    break
            with connection:
                connection.settimeout(10)
                message = connection.recv(8192).decode("utf-8")
            received_nonce, _, callback_url = message.partition("\n")
            if received_nonce != nonce:
                raise ElearnError("Invalid local sign-in handoff.")
            token = decode_handoff(callback_url, passport)
            # A handoff is only successful if the school's API accepts this token.
            info = _post("core_webservice_get_site_info", token=token)
            if not isinstance(info, dict) or not info.get("userid"):
                raise ElearnError("Moodle did not confirm the signed-in account.")
            save_token(token)
        finally:
            PENDING.unlink(missing_ok=True)


def receive_callback(url: str) -> None:
    """Called by the OS URI registration, in a separate short-lived process."""
    if not url.startswith(SCHEME + "://token="):
        return
    try:
        state = json.loads(PENDING.read_text(encoding="utf-8"))
        with socket.create_connection(("127.0.0.1", int(state["port"])), timeout=5) as connection:
            connection.sendall((state["nonce"] + "\n" + url).encode("utf-8"))
    except (OSError, ValueError, KeyError):
        pass  # Do not echo a credential-bearing URL in an error message.


if __name__ == "__main__" and len(sys.argv) == 2:
    receive_callback(sys.argv[1])
