"""Real check that this OS delivers a sign-in callback. Uses dummy data, no account.

Registers the URL handler for the current user, then opens a callback URL the
way a browser would. Run: python tests/check_handler.py
"""

import json
import os
import socket
import subprocess
import sys

from estin_elearn import handoff

URL = handoff.SCHEME + "://token=ZHVtbXk6Ojpk+dW1teQ/abc=="

if handoff.PENDING.exists():
    sys.exit("A login is in progress.")
{"win32": handoff.register_windows_handler, "darwin": handoff.register_macos_handler}.get(
    sys.platform, handoff.register_linux_handler)()
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(40)
    handoff.HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    handoff.PENDING.write_text(json.dumps({"port": listener.getsockname()[1], "nonce": "n", "passport": "p"}))
    try:
        if sys.platform == "win32":
            os.startfile(URL)
        else:
            subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", URL], check=True, timeout=40)
        connection, _ = listener.accept()
        with connection:
            nonce, _, received = connection.recv(8192).decode().partition("\n")
    finally:
        handoff.PENDING.unlink(missing_ok=True)
        handoff.FALLBACK.unlink(missing_ok=True)
if nonce != "n" or received.removesuffix("/") != URL:
    sys.exit("The callback arrived damaged.")
print(f"OK: {sys.platform} delivered the callback.")
