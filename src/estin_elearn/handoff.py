"""Windows URI-scheme handoff from the default browser to the waiting CLI."""

import json
import os
import secrets
import socket
import sys
import webbrowser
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


def login_default_browser() -> None:
    register_windows_handler()
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    passport = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(300)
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
            print("Complete Google sign-in in your default browser. If prompted, allow it to open ESTIN Elearn. Waiting 5 minutes...", file=sys.stderr)
            try:
                connection, _ = listener.accept()
            except socket.timeout as exc:
                raise ElearnError("Sign-in timed out; no token was saved.") from exc
            with connection:
                connection.settimeout(10)
                message = connection.recv(8192).decode("utf-8")
            received_nonce, _, callback_url = message.partition("\n")
            if received_nonce != nonce:
                raise ElearnError("Invalid local sign-in handoff.")
            token = decode_handoff(callback_url, passport)
            save_token(token)
            # A handoff is only successful if the school's API accepts this token.
            try:
                info = _post("core_webservice_get_site_info")
                if not isinstance(info, dict) or not info.get("userid"):
                    raise ElearnError("Moodle did not confirm the signed-in account.")
            except ElearnError:
                (HOME / "auth.json").unlink(missing_ok=True)
                raise
        finally:
            PENDING.unlink(missing_ok=True)


def receive_callback(url: str) -> None:
    """Called by Windows URI registration, in a separate short-lived process."""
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
