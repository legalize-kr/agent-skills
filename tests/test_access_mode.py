import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.validate_claude_plugin_package import CLI_PIN

SCRIPT = Path(__file__).resolve().parents[1] / "skills/legalize-kr/scripts/select_access_mode.py"
SPEC = importlib.util.spec_from_file_location("select_access_mode", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class AccessModeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        env = patch.dict(os.environ, {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def clone(self, name="legalize-kr", bare=False):
        os.environ["LEGALIZE_LOCAL_ROOT"] = str(self.root)
        repo = self.root / (name + ".git" if bare else name)
        subprocess.run(["git", "init", "-q", "--bare", str(repo)] if bare else
                       ["git", "init", "-q", str(repo)], check=True)
        git = ["git", "-C", str(repo)]
        blob = subprocess.check_output([*git, "hash-object", "-w", "--stdin"], input=b"fixture").strip().decode()
        entry = f"100644 blob {blob}\t{name}.md\n"
        tree = subprocess.check_output([*git, "mktree"], input=entry, text=True).strip()
        commit = subprocess.check_output([*git, "-c", "user.name=test", "-c", "user.email=test@example.test",
                                          "commit-tree", tree, "-m", "fixture"], text=True).strip()
        subprocess.run([*git, "update-ref", "HEAD", commit], check=True)
        return repo

    @patch.object(MODULE, "detect_tools", return_value={})
    def test_connected_tools_work_without_local_commands(self, _detect):
        for task in ("single", "article", "search", "compare", "list", "agent"):
            for scope in ("laws", "precedents", "admrules", "ordinances", "all"):
                with self.subTest(task=task, scope=scope):
                    result = MODULE.recommend(task, scope, mcp_connected=True)
                    self.assertEqual(result.primary, "mcp")
                    self.assertEqual(result.example_commands, [])

    @patch.object(MODULE, "detect_tools", return_value={"git": True})
    def test_prepare_missing_clone_only_online(self, _detect):
        for task in ("bulk", "history"):
            result = MODULE.recommend(task, "ordinances", mcp_connected=True)
            self.assertEqual(result.primary, "git-clone")
            self.assertIn("ordinance-kr.git", result.example_commands[0])

    @patch.object(MODULE, "detect_tools", return_value={"legalize": True})
    def test_no_clone_cli(self, _detect):
        self.assertEqual(MODULE.recommend("article", "laws").primary, "legalize-cli")
        self.assertIn("laws list", MODULE.recommend("list", "laws").example_commands[0])
        search = MODULE.recommend("search", "laws")
        self.assertIn("search", search.example_commands[0])
        self.assertIn("--in laws", search.example_commands[0])
        self.assertIn("path", " ".join(search.reasons))
        os.environ["LEGALIZE_GITHUB_TOKEN"] = "dummy"
        self.assertTrue(MODULE.recommend("search", "all").token_present)

    def test_setup_uses_available_tool(self):
        for tools, start in (({"legalize-mcp": True}, "legalize-mcp"), ({"uvx": True}, "uvx"),
                             ({"pipx": True}, "pipx install")):
            with patch.object(MODULE, "detect_tools", return_value=tools):
                rec = MODULE.recommend("agent", "all")
                self.assertEqual(rec.primary, "mcp")
                self.assertTrue(rec.example_commands[0].startswith(start))
                if start != "legalize-mcp":
                    self.assertIn(CLI_PIN, rec.example_commands[0])
        with patch.object(MODULE, "detect_tools", return_value={"uvx": True}):
            self.assertIn(CLI_PIN, MODULE.recommend("article", "laws").example_commands[0])

    def test_configured_root_and_upstream_lookup(self):
        self.clone()
        with patch.object(MODULE, "detect_tools", return_value={"legalize": True, "git": True}):
            local = MODULE.recommend("article", "laws")
            self.assertIn("LEGALIZE_LOCAL_ROOT", " ".join(local.reasons))
            self.assertNotIn("ignore LEGALIZE_LOCAL_ROOT", " ".join(local.reasons))
            self.assertTrue(local.example_commands[0].startswith("legalize laws article"))
            latest = MODULE.recommend("article", "laws", latest=True)
            self.assertTrue(latest.example_commands[0].startswith("LEGALIZE_LOCAL_ROOT= legalize laws article"))
            self.assertEqual(os.environ["LEGALIZE_LOCAL_ROOT"], str(self.root))
            self.assertEqual(MODULE.recommend("article", "laws", latest=True, offline=True).primary, "git-local")

    def test_no_remote_escape_when_unavailable(self):
        for root in (None, "relative", str(self.root / "missing"), str(self.root)):
            if root:
                os.environ["LEGALIZE_LOCAL_ROOT"] = root
            for task in ("offline", "agent", "search", "bulk", "history"):
                rec = MODULE.recommend(task, "all", mcp_connected=True, offline=task != "offline")
                self.assertEqual((rec.primary, rec.fallbacks, rec.example_commands), ("unavailable", [], []))

    def test_local_scopes_and_latest(self):
        self.clone()
        self.clone("precedent-kr", bare=True)
        for task in ("bulk", "history", "search", "offline"):
            rec = MODULE.recommend(task, "all")
            self.assertEqual(rec.primary, "git-local")
            self.assertIn("admrules", " ".join(rec.reasons))
            self.assertEqual(len(rec.example_commands), 2)
            self.assertIn("precedent-kr.git", rec.example_commands[1])
            self.assertNotIn("clone", " ".join(rec.example_commands))
        self.assertIn("grep", MODULE.recommend("search", "laws").example_commands[0])
        self.assertEqual(MODULE.recommend("search", "laws", latest=True, mcp_connected=True).primary, "mcp")
        local = MODULE.recommend("single", "laws", offline=True, latest=True, mcp_connected=True)
        self.assertEqual(local.primary, "git-local")
        self.assertIn("freshness", " ".join(local.reasons))
        self.assertFalse(local.fallbacks)

    def test_local_commands_ignore_inherited_git_repository(self):
        self.root = self.root / "local clones"
        self.root.mkdir()
        laws = self.clone()
        precedents = self.clone("precedent-kr", bare=True)
        for scope, repo, other in (("laws", laws, precedents), ("precedents", precedents, laws / ".git")):
            head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True)
            for variable in ("GIT_DIR", "GIT_COMMON_DIR"):
                with self.subTest(scope=scope, variable=variable), patch.dict(os.environ, {variable: str(other)}):
                    for task, expected in (("list", f"{MODULE.REPOS[scope]}.md\n"), ("offline", head)):
                        rec = MODULE.recommend(task, scope, offline=True)
                        self.assertEqual(rec.primary, "git-local")
                        command, = rec.example_commands
                        self.assertEqual(subprocess.check_output(["sh", "-c", command], text=True), expected)

    def test_broken_shallow_and_partial_clones(self):
        for name in ("legalize-kr", "precedent-kr"):
            (self.root / name).mkdir()
        partial = self.clone("admrule-kr", bare=True)
        shallow = self.clone("ordinance-kr")
        subprocess.run(["git", "-C", str(partial), "config", "remote.origin.promisor", "true"], check=True)
        (shallow / ".git/shallow").write_bytes(subprocess.check_output(["git", "-C", str(shallow), "rev-parse", "HEAD"]))
        self.assertEqual(MODULE.recommend("offline", "all").primary, "unavailable")
        self.assertNotIn("clone", " ".join(MODULE.recommend("history", "laws").example_commands))

    def test_unborn_head_and_missing_git(self):
        os.environ["LEGALIZE_LOCAL_ROOT"] = str(self.root)
        subprocess.run(["git", "init", "-q", str(self.root / "legalize-kr")], check=True)
        self.assertEqual(MODULE.recommend("offline", "laws").primary, "unavailable")
        self.clone("precedent-kr")
        with patch.object(MODULE, "detect_tools", return_value={"legalize": True}):
            self.assertEqual(MODULE.recommend("offline", "precedents").primary, "unavailable")

    def test_script_json_all_local(self):
        for repo in ("legalize-kr", "precedent-kr", "admrule-kr", "ordinance-kr"):
            self.clone(repo)
        result = json.loads(subprocess.check_output([
            sys.executable, str(SCRIPT), "--task", "search", "--scope", "all",
            "--mcp-connected", "--local-only", "--json",
        ]))
        self.assertEqual(set(result), {"primary", "fallbacks", "reasons", "example_commands", "token_present", "detected_tools"})
        self.assertEqual(result["primary"], "git-local")
        self.assertFalse(result["token_present"])
        self.assertFalse(result["fallbacks"])
        self.assertEqual(len(result["example_commands"]), 4)
        for command in result["example_commands"]:
            self.assertIn("HEAD", command)
            self.assertNotIn("https", command)
