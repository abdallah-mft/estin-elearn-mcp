#!/bin/sh
# Install the tool the way a student does on a bare Linux system, then check that
# the desktop hands the sign-in link back. Run in a container, from the repository.
set -eu
if command -v pacman; then pacman -Syu --noconfirm --needed curl xdg-utils
elif command -v apt-get; then apt-get update -q && apt-get install -yq curl ca-certificates xdg-utils
elif command -v dnf; then dnf install -yq curl xdg-utils
elif command -v zypper; then zypper -qn install curl tar gzip gawk findutils xdg-utils
elif command -v apk; then apk add -q curl xdg-utils
fi >/dev/null
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv tool install .
estin-elearn --version
estin-elearn setup cursor
python="$(uv tool dir)/estin-elearn/bin/python"
uv pip install --python "$python" --no-deps ./library
"$python" -m unittest discover -s tests
# xdg-open ignores app links without a display; the value is enough.
DISPLAY=:99 "$python" tests/check_handler.py
