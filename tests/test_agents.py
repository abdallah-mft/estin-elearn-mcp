import json
import plistlib
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from estin_elearn import handoff, setup_agents
from estin_elearn.client import ElearnError


class SetupTests(unittest.TestCase):
    entry = {"command": "/bin/estin-elearn-mcp"}

    def test_keeps_existing_servers_and_can_rerun(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "new" / "mcp.json"
            setup_agents.add_to_file(path, "mcpServers", self.entry)
            path.write_text(json.dumps({"other": 1, "mcpServers": {"x": {"command": "é"}}}), encoding="utf-8-sig")
            for _ in range(2):
                setup_agents.add_to_file(path, "mcpServers", self.entry)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data, {"other": 1, "mcpServers": {"x": {"command": "é"}, "estin-elearn": self.entry}})
            self.assertEqual([p.name for p in path.parent.iterdir()], ["mcp.json"])

    def test_every_file_agent_gets_its_own_file(self):
        with patch.object(setup_agents, "server_command", return_value="/bin/s"):
            files = {agent: setup_agents.config_file(agent) for agent in setup_agents.FILES}
        self.assertEqual(len({path for path, _, _ in files.values()}), len(setup_agents.FILES))
        self.assertEqual(files["antigravity"][0].parts[-3:], (".gemini", "config", "mcp_config.json"))
        self.assertEqual(files["antigravity"][1:], ("mcpServers", {"command": "/bin/s"}))

    def test_unparseable_config_is_untouched(self):
        for text in ('{"mcpServers": {} // note\n}', "[]", '{"mcpServers": []}'):
            with TemporaryDirectory() as root:
                path = Path(root) / "mcp.json"
                path.write_text(text)
                with self.assertRaises(ElearnError):
                    setup_agents.add_to_file(path, "mcpServers", self.entry)
                self.assertEqual(path.read_text(), text)

    def test_agent_command_failure_is_reported(self):
        failed = subprocess.CompletedProcess([], 1, "", "boom")
        with patch("estin_elearn.setup_agents.shutil.which", return_value="/bin/x"), patch(
                "estin_elearn.setup_agents.server_command", return_value="/bin/s"), patch(
                "estin_elearn.setup_agents.subprocess.run", return_value=failed), self.assertRaisesRegex(ElearnError, "boom"):
            setup_agents.setup("codex")


class PlatformLoginTests(unittest.TestCase):
    def test_macos_handler_bundle(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            ran = []

            def run(args, **_):
                ran.append(args[0].rsplit("/", 1)[-1])
                if args[0] == "osacompile":
                    contents = Path(args[2]) / "Contents"
                    contents.mkdir(parents=True)
                    (contents / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "applet"}))
                return subprocess.CompletedProcess(args, 0)

            with patch.object(handoff, "HOME", home), patch("estin_elearn.handoff.subprocess.run", side_effect=run):
                handoff.register_macos_handler()
            info = plistlib.loads((home / "ESTIN Elearn.app" / "Contents" / "Info.plist").read_bytes())
            self.assertEqual(info["CFBundleURLTypes"][0]["CFBundleURLSchemes"], ["moodlemobile"])
            self.assertEqual(info["CFBundleExecutable"], "applet")
            self.assertEqual(ran, ["osacompile", "codesign", "lsregister"])
        self.assertIn('quoted form of "/a b/\\"py"', handoff.macos_applescript('/a b/"py'))

    def test_linux_entry_quotes_only_when_needed(self):
        self.assertIn("\nExec=/usr/bin/python3 -m ", handoff.linux_desktop_entry("/usr/bin/python3"))
        self.assertIn('\nExec="/my env/python3" -m ', handoff.linux_desktop_entry("/my env/python3"))

    def test_falls_back_to_manual_only_in_a_terminal(self):
        with patch("estin_elearn.handoff.register_default_handler", side_effect=ElearnError("no desktop.")), patch(
                "estin_elearn.handoff.login_manual") as manual, patch("estin_elearn.handoff.sys.stdin") as stdin:
            stdin.isatty.return_value = True
            handoff.login()
            manual.assert_called_once_with()
            stdin.isatty.return_value = False
            with self.assertRaisesRegex(ElearnError, "login --manual"):
                handoff.login()
            manual.assert_called_once_with()

    def test_manual_address_ends_on_a_copyable_link(self):
        self.assertIn("confirmed=1", handoff.launch_url("p", show_link=True))
        self.assertNotIn("confirmed", handoff.launch_url("p"))


if __name__ == "__main__":
    unittest.main()
