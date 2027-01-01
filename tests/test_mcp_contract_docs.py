import json
import re
import unittest
from pathlib import Path

from scripts.validate_claude_plugin_package import CLI_PIN, PLUGIN_VERSION

ROOT = Path(__file__).resolve().parents[1]


class MCPContractDocsTest(unittest.TestCase):
    def test_remote_guides_use_current_sites_service(self) -> None:
        for path in ("README.md", "skills/legalize-kr/SKILL.md", "skills/legalize-kr/references/access-options.md"):
            text = (ROOT / path).read_text(encoding="utf-8")
            with self.subTest(path=path):
                self.assertIn("https://chatgpt.legalize.kr", text)
                self.assertIn("OAuth", text)
                self.assertNotIn("mcp.legalize.kr", text)
                self.assertNotIn("MCP_API_KEY", text)
                self.assertNotIn("has not adopted 2.0", text)
                self.assertNotIn("not covered by this 2.0", text)

    def test_docs_separate_mcp_2_and_cli_1(self) -> None:
        skill = (ROOT / "skills/legalize-kr/SKILL.md").read_text(encoding="utf-8")
        for marker in ('schema_version: "2.0"', 'schema_version: "1.0"',
                       "laws_diff", "version.*", "source.*", "warnings[]",
                       "PATH_SEARCH_ONLY", "PARTIAL_SEARCH", "AMBIGUOUS_MATCH"):
            with self.subTest(marker=marker):
                self.assertIn(marker, skill)

    def test_sites_access_uses_host_oauth_and_personal_keys(self) -> None:
        text = (ROOT / "skills/legalize-kr/references/access-options.md").read_text(encoding="utf-8")
        sites = text.split("### Remote MCP through OpenAI Sites", 1)[1].split("## Git Clone Patterns", 1)[0]
        for marker in ("OAuth resource", "Created by", "personal GitHub key", "AUTH_REQUIRED", "https://chatgpt.legalize.kr/settings", "not shared with other users"):
            with self.subTest(marker=marker):
                self.assertIn(marker, sites)

    def test_admrule_layout_identifies_original_attachments(self) -> None:
        text = (ROOT / "skills/legalize-kr/references/data-layout.md").read_text(encoding="utf-8")
        rules = text.split("## Administrative Rules", 1)[1].split("## Local Ordinances", 1)[0]
        self.assertIn("- `첨부파일`", rules)
        guide, separator, _ = rules.partition("`본문출처: parsing-failed`")
        self.assertTrue(separator)
        guide = guide.split("`본문출처: attachment-only`", 1)[1]
        for marker in ("`첨부파일`", "`별표구분: 원문첨부`", "`파일링크`"):
            self.assertIn(marker, guide)

    def test_admrule_historical_edition(self) -> None:
        root = ROOT / "skills/legalize-kr"
        text = (root / "references/mcp-workflows.md").read_text(encoding="utf-8")
        rules = text.split("## Administrative rules", 1)[1].split("## Local ordinances", 1)[0]
        for marker in ("admrules_get", "neither `date` nor `semantic`", "Sites", "CLI 0.7.0", "source.ref",
                       "행정규칙ID", "발령번호", "발령일자", "시행일자", "행정규칙일련번호", "law.go.kr",
                       "git show", "부칙", "official source", "appendix"):
            self.assertIn(marker, rules)
        self.assertNotIn("admRulSeq", rules)
        self.assertRegex(rules, r"2026년 2월 20일[^\n]*제530호[^\n]*2100000261686[^\n]*issued and effective 2025-07-13")
        self.assertRegex(rules, r"2026-03-02[^\n]*제555호[^\n]*2100000274694[^\n]*issued 2026-02-12[^\n]*effective 2026-03-01")
        for block in re.findall(r"```json\n(.*?)\n```", rules, re.S):
            call = json.loads(block)
            if call["name"] == "admrules_get":
                self.assertFalse({"date", "semantic"} & call["arguments"].keys())

        skill = (root / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("For statutory law tools that expose `semantic`", skill)
        self.assertIn("For historical administrative rules, see `references/mcp-workflows.md`.", skill)

    def test_law_paths_preserve_selected_family(self) -> None:
        skill = (ROOT / "skills/legalize-kr/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("returned full path as `law_name`", skill)
        self.assertNotIn("Do not pass a repository path as `law_name`", skill)
        workflow = (ROOT / "skills/legalize-kr/references/mcp-workflows.md").read_text(encoding="utf-8")
        self.assertIn("ask the user to select a returned path", workflow)

    def test_local_law_sections(self) -> None:
        root = ROOT / "skills/legalize-kr"
        workflow = (root / "references/mcp-workflows.md").read_text(encoding="utf-8")
        section = workflow.split("## Supplements and search within one law", 1)[1].split("## Precedents", 1)[0]
        examples = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", section)]
        tools = {ex["name"]: ex["arguments"] for ex in examples}
        self.assertEqual(tools["laws_supplements"]["supplement_date"], "2025-12-23")
        self.assertEqual(tools["laws_supplement"]["supplement_no"], "21221")
        self.assertEqual(tools["laws_search"]["match"], "article_no")
        for marker in ("0.7.0", "Sites", "candidates", "block_id", "next_cursor", "source.ref",
                       'section="main"', 'section="supplement"', "laws_get"):
            self.assertIn(marker, section)
        skill = (root / "SKILL.md").read_text(encoding="utf-8")
        options = (root / "references/access-options.md").read_text(encoding="utf-8")
        self.assertIn("provides 14 tools", skill)
        self.assertIn("Sites provides 11 tools", skill)
        self.assertIn("Local stdio 0.7.0 provides these tools", section)
        self.assertIn("The pinned CLI 0.7.0 supports all three commands", options)
        for name in tools:
            self.assertIn(name, skill)
            self.assertIn(name.replace("_", " "), options)
        for flag in ("--block-id", "--cursor", "--article-no", "--match article_no"):
            self.assertIn(flag, options)

    def test_manifests_pin_same_cli(self) -> None:
        self.assertEqual(CLI_PIN, "legalize-cli[mcp]==0.7.0")
        for path in ("plugin.json", ".claude-plugin/plugin.json", "gemini-extension.json"):
            self.assertEqual(json.loads((ROOT / path).read_text(encoding="utf-8"))["version"], PLUGIN_VERSION)
        for path in (".mcp.json", "gemini-extension.json"):
            servers = json.loads((ROOT / path).read_text(encoding="utf-8"))["mcpServers"]
            self.assertEqual(servers, {"legalize-kr": {"command": "uvx", "args": ["--from", CLI_PIN, "legalize-mcp"]}})
        for path in ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
            self.assertEqual(json.loads((ROOT / path).read_text(encoding="utf-8"))["mcpServers"], "./.mcp.json")

    def test_active_install_commands_are_pinned(self) -> None:
        for path in ("README.md", "skills/legalize-kr/SKILL.md", "skills/legalize-kr/references/access-options.md"):
            text = (ROOT / path).read_text(encoding="utf-8")
            installs = re.findall(r"""(?:pipx install|uvx(?: --from)?) ['"]?(legalize-cli[^\s'"`]+|legalize-cli)""", text)
            self.assertIn(CLI_PIN, installs)
            self.assertLessEqual(set(installs), {CLI_PIN, CLI_PIN.replace("[mcp]", "")})

    def test_search_evidence_and_transport(self) -> None:
        workflow = (ROOT / "skills/legalize-kr/references/mcp-workflows.md").read_text(encoding="utf-8")
        for marker in ("source.repository", "source.path", "source.ref", "requested_strategy",
                       "actual_strategy", "searched_fields", "outcomes", "complete", "truncated",
                       "total_matches", "has_more", "LOCAL_SNAPSHOT", "LOCAL_REPOSITORY_ERROR",
                       "REQUEST_BUDGET_EXCEEDED", "PARTIAL_SEARCH", "PATH_SEARCH_ONLY",
                       "SEARCH_FALLBACK", "SEARCH_INDEX_NOT_SNAPSHOT", "Sites", "stdio", "OAuth"):
            self.assertIn(marker, workflow)
        self.assertNotIn("shared content search", workflow)
        options = (ROOT / "skills/legalize-kr/references/access-options.md").read_text(encoding="utf-8")
        for marker in ("resolved_commit_sha", "token_used", "match_type", "--local-only", "git-local",
                       "FETCH_HEAD", "shallow", "partial clone", "Sites plugin cannot read"):
            self.assertIn(marker, options)

    def test_search_rejection_guidance_is_versioned(self) -> None:
        root = ROOT / "skills/legalize-kr"
        self.assertIn("rejected request", (root / "SKILL.md").read_text(encoding="utf-8"))
        options = (root / "references/access-options.md").read_text(encoding="utf-8")
        self.assertNotIn("Retry with a simpler keyword", options)
        self.assertIn("exits 1 with an empty stdout", options)
        workflow = (root / "references/mcp-workflows.md").read_text(encoding="utf-8")
        guidance = next(line for line in workflow.splitlines() if "SEARCH_QUERY_INVALID" in line)
        for marker in ("0.7.0", "Sites", "SEARCH_REQUEST_REJECTED", "retryable=false",
                       "outcomes[].error_code", "total_matches=null"):
            self.assertIn(marker, guidance)

    def test_offline_guidance_distinguishes_legacy_and_current_cli(self) -> None:
        for path in ("README.md", "skills/legalize-kr/SKILL.md", "skills/legalize-kr/references/access-options.md"):
            text = (ROOT / path).read_text(encoding="utf-8")
            with self.subTest(path=path):
                self.assertIn("PyPI 0.5.3", text)
                self.assertIn(CLI_PIN, text)
                self.assertIn("LEGALIZE_LOCAL_ROOT", text)
                self.assertIn("--offline --no-cache", text)
                self.assertNotIn("unreleased source", text)
                self.assertNotIn("unreleased `cli-tools`", text)
                self.assertNotIn("아직 릴리스되지 않은", text)
                self.assertNotIn("Use `--offline` only when the needed data is already cached", text)
        options = (ROOT / "skills/legalize-kr/references/access-options.md").read_text(encoding="utf-8")
        for marker in ("exits 9", "LOCAL_SNAPSHOT", "token_used",
                       "strategy_used", "--heavy-content-scan", "LOCAL_REPOSITORY_ERROR"):
            self.assertIn(marker, options)

    def test_local_revision_batch_guidance(self) -> None:
        options = (ROOT / "skills/legalize-kr/references/access-options.md").read_text(encoding="utf-8")
        for marker in ("시행일자", "checks every candidate", "60-second local MCP deadline"):
            self.assertIn(marker, options)

    def test_full_titles_keep_published_cli_guidance(self) -> None:
        workflow = (ROOT / "skills/legalize-kr/references/mcp-workflows.md").read_text(encoding="utf-8")
        self.assertIn("주택도시기금법 시행령", workflow)
        self.assertIn("Earlier CLI releases require separate name and category", workflow)
