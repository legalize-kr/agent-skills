import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.package_claude_plugin import package
from scripts.validate_claude_plugin_package import CLI_PIN, validate

ROOT = Path(__file__).resolve().parents[1]


class PluginArtifactTest(unittest.TestCase):
    def test_packaged_zip_has_pinned_contract(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "plugin.zip"
            package(ROOT, output)
            validate(str(output))
            with zipfile.ZipFile(output) as archive:
                for path in (ROOT / "skills/legalize-kr").glob("references/*.md"):
                    self.assertEqual(archive.read(path.relative_to(ROOT).as_posix()), path.read_bytes())

    def test_reject_inconsistent_or_private_package(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "plugin.zip"
            package(ROOT, output)
            with zipfile.ZipFile(output) as archive:
                files = {name: archive.read(name) for name in archive.namelist()}
            mcp = json.loads(files[".mcp.json"])
            mcp["mcpServers"]["legalize-kr"]["env"] = {"LEGALIZE_LOCAL_ROOT": "private"}
            script = "skills/legalize-kr/scripts/select_access_mode.py"
            workflow = "skills/legalize-kr/references/mcp-workflows.md"
            for name, content in (
                (".mcp.json", json.dumps(mcp)),
                (script, files[script].replace(CLI_PIN.encode(), b"legalize-cli[mcp]==0.0.1")),
                (workflow, files[workflow].replace(b"SEARCH_REQUEST_REJECTED", b"UNKNOWN")),
                (workflow, None),
                ("skills/legalize-kr/.env", b""),
            ):
                with self.subTest(name=name):
                    with zipfile.ZipFile(output, "w") as archive:
                        for path, body in {**files, name: content}.items():
                            if body is not None:
                                archive.writestr(path, body)
                    with self.assertRaises(SystemExit):
                        validate(str(output))
