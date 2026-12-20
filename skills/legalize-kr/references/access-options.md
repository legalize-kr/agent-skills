# Access Options

Use this reference when deciding how to retrieve or analyze Legalize-KR data.

## Decision Matrix

| Method | Use When | Strengths | Tradeoffs |
|---|---|---|---|
| Connected MCP tools | Legalize-KR tools are available in the conversation | Direct retrieval without local installation | Host connection, Site audience, and server request limits apply |
| `legalize-cli` | One-off lookup, JSON output, date-based law article retrieval | Reads clones, cached responses or GitHub across all four datasets | Requires installation for offline use. GitHub limits apply to online requests. |
| Local MCP server | An MCP-capable agent can run local stdio tools | Structured calls with optional local clones | Requires host setup. Missing datasets can trigger GitHub requests. |
| Git clone | Bulk grep, offline work, Git history/diff, reproducible snapshots | Full Markdown corpus, native `git log`/`git diff`, no API calls after clone | Larger local checkout; path knowledge required; data repos may be force-pushed |
| Direct GitHub/raw | Known path, tiny retrieval, no install desired | Minimal tooling, easy to cite URL | Brittle for search/disambiguation; rate limits for API; no helper parsing |
| `https://legalize.kr/llms.txt` | Prompt bootstrap or quick public overview | Compact LLM-friendly context | Summary only; verify detailed/current behavior against repo READMEs or `legalize-cli --help` |

## Recommended Defaults

- For a pinned commit, use direct Git with the exact SHA. For local-only requests, use existing Git objects directly or the installed CLI 0.7.0 with `--offline --no-cache`. Avoid connected MCP, package runners, clone and fetch. Report gaps and ask before changing scope.
- For ordinary online retrieval, use connected Legalize-KR tools first. Read `mcp-workflows.md` for the search-to-document workflow. If the transport is unknown, say so.
- For shell access without a clone, use `legalize` with `--json`. Direct GitHub API, repository pages or raw files work for known public paths. Verify the ref, path and source before citing.
- For agent product setup with local tool execution: configure `legalize-mcp`.
- For non-developer users, use the host's plugin selection and connection controls. Installation alone does not prove tool availability in the current conversation.
- For exhaustive body search, bulk analysis or history, reuse full Git repositories first. Check the actual executable with `legalize --version` and `legalize --help`.

The helper checks only the named children of `LEGALIZE_LOCAL_ROOT` (absolute parent) or the current directory if unset. It checks Git metadata, shallow state and HEAD without querying a remote or scanning the corpus. Verify the mirror identity, required files and revision yourself. A successful probe cannot prove object completeness or freshness.

| Helper input | Decision |
|---|---|
| `--task offline`, `--offline` or `--local-only` | Use `git-local` for available datasets. Stop on `unavailable`. These flags constrain the recommendation only. |
| `--task search --scope all` with some clones | Search local Markdown first. Name missing datasets. If online access is allowed, query each missing scope separately and report its actual coverage. |
| `--latest` | Online CLI examples clear `LEGALIZE_LOCAL_ROOT` for that command only. Verify each upstream ref and retrieval date. With a local-only constraint, state that freshness remains unverified unless independently established. |
| `--mcp-connected` | Only pass this for tools actually exposed here. The helper cannot infer their transport, version or token from the shell. |

### Reading published CLI results

- In CLI JSON 1.0, read `resolved_commit_sha` for `laws get`, `laws article`, `laws supplements`, `laws supplement` and `laws search`. For `laws diff`, check both `a` and `b`. A selected revision can predate the dataset HEAD. Global `search` results do not supply this SHA.
- `--no-cache` bypasses disk caching. Only the CLI offers `--offline`. Stdio can use GitHub for missing datasets.
- `metadata` aliases `tree`. CLI `--strategy code` can fall back to paths. Check `items[].source`, `match_type` (`title` for path or `body`) and `warnings`. Neither `strategy_used` nor `token_used` proves body coverage.
- Path search uses the whole input. For code search the CLI forwards the normalized argument to GitHub, where punctuation can affect parsing. HTTP 422 is a failed request. Check the exit status before reading JSON. Do not count a failure as zero matches or automatically change the keyword. See `mcp-workflows.md` for spelling variants and source checks.
- The CLI slices the combined items at `--limit` without MCP's per-dataset totals. Check individual scopes before interpreting zero matches. Avoid expensive `--heavy-content-scan` by default. In tree mode it can fetch every file without a path hit for laws, administrative rules and ordinances. Precedents stay path-only.

## CLI Patterns

```bash
# List and fetch laws.
legalize laws list --category 법률 --json
legalize laws get 민법 --date 2024-01-01 --json
legalize laws article 민법 제750조 --json

# Compare a law across dates.
legalize laws diff 근로기준법 근로기준법 \
  --date-a 2020-01-01 \
  --date-b 2024-01-01 \
  --mode article \
  --json

# Search all datasets.
legalize search "점유취득시효" --in all --json

# Administrative rules and local ordinances.
legalize admrules list --agency 행정안전부 --type 고시 --json
legalize ordinances list --jurisdiction 서울특별시 --type 조례 --json
```

### Law section commands

Check `legalize laws --help` first. The pinned CLI 0.7.0 supports all three commands. For offline access, append `--offline --no-cache` with a verified full clone.

```bash
legalize laws supplements 소득세법 --supplement-date 2025-12-23 --json
legalize laws supplement 소득세법 --supplement-date 2025-12-23 --supplement-no 21221 --article-no 제1조 --json
legalize laws search 'kr/근로기준법/법률(법률).md' 제43조 --match article_no --json
```

Check `path`, `resolved_commit_sha` and `warnings`. Use the selected `--block-id` instead of the pair for duplicates. Pass `--cursor` with `next_cursor` and the same arguments to continue. See [the MCP workflow](mcp-workflows.md#supplements-and-search-within-one-law) for selection and matching rules.

### Offline access and search coverage

Check `legalize --version` before using local clones. This plugin pins 0.7.0. PyPI 0.5.3 can send requests even with `--offline`. Use direct Git if the installed version is unknown.

- The CLI and local stdio MCP read each available clone's `HEAD` under an absolute
  `LEGALIZE_LOCAL_ROOT`. They never refresh it. Missing datasets can go to GitHub.
  An unreadable clone fails locally (`LOCAL_REPOSITORY_ERROR` in MCP).
  If Git returns an incomplete object, report the failure. Do not use a partial document or silently substitute a different snapshot.
- For `시행일자`, 0.7.0 reads local law revisions in batches and checks every candidate. The 60-second local MCP deadline still applies. A timeout does not establish that a law or revision is absent.
- On a GitHub code search rejection (HTTP 422), the CLI exits 1 with an empty stdout and a diagnostic on stderr. Only an explicit parser diagnostic identifies a query syntax error.
- CLI `--offline` blocks GitHub requests. A previously fetched `legalize laws list`
  can use fresh ETag responses. `laws get` needs a full law clone offline.
  `--offline --no-cache` skips the disk cache. A required network request exits 9.
- CLI `auto` chooses one strategy across the scope. Read `warnings` alongside
  `strategy_used` for dataset fallbacks, including zero hits. In `tree` mode,
  `--heavy-content-scan` checks bodies of files without path matches except
  for precedents, which remain path-only. A title match does not verify the body.
- Local MCP `auto` chooses per dataset. Check `outcomes`, `LOCAL_SNAPSHOT` and
  `source.ref`. The hosted Sites plugin cannot read these local clones.

With a full law clone in the current directory, use the installed CLI directly:

```bash
export LEGALIZE_LOCAL_ROOT="$PWD"
legalize laws list --page-size 2 --offline --no-cache --json
```

Use the parent of `legalize-kr/` or `legalize-kr.git/`. For stdio, set the absolute parent in the host's private server environment and restart that process. Never pass a local directory as a tool argument or add it to shared configuration. Verify `snapshot.ref` for lists or `source.ref` for documents. The helper can inspect the current directory without this variable, but CLI and stdio require it to enable local clones.

CLI `auto` searches bodies when all selected datasets are local or a token is configured. With no token and a missing clone, CLI `auto` chooses paths across the whole request. Explicit CLI `code` can mix local bodies with remote paths. MCP explicit `code` reports errors for unsupported scopes. CLI `token_used` records whether a request actually carried a token.

The CLI splits local body queries into terms that must all occur in a file, possibly on different lines. In a POSIX shell, `"개인정보 처리"` passes two terms in one argument. `'"개인정보 처리"'` preserves the inner double quotes to request a phrase. Local MCP treats the entire keyword as one phrase, including any quote characters. Spaces and punctuation matter. GitHub indexing, query parsing and ordering can differ. Do not assume identical hit sets.

## Law Date Semantics

`laws as-of`, `laws get`, `laws article`, `laws diff`, and MCP `laws_get` /
`laws_article` / `laws_diff` accept both `공포일자` and `시행일자`:

```bash
# Explicit compatibility behavior: latest file promulgated by the date.
legalize laws get 민법 --date 2024-10-01 --semantic 공포일자 --json

# File version in force by its frontmatter enforcement date.
legalize laws article 민법 제1조 --date 2024-10-01 --semantic 시행일자 --json
```

- The default is `공포일자`. If that version had not yet entered into force,
  the JSON response has `warning`.
- Use `시행일자` for a request about the file version in force on a date.
- The decision is file-level only. `file_effective_date_only: true` excludes
  article-specific effective dates, supplementary-rule application cases, and
  transitional measures. Report this limitation when it affects the answer.
- For a date before 1970, the selection uses the actual frontmatter date rather
  than the epoch-clamped Git author date.
- Cite `semantic`, `requested_date`, `resolved_version_date`, and the selected
  commit SHA in date-sensitive answers. Effective-date selection can inspect many candidate files. Narrow the law and date range when appropriate. Never change the requested date basis to avoid a timeout.

## Rate Limits

GitHub REST API limits are usually:

- Unauthenticated: 60 requests/hour per IP.
- Authenticated: 5,000 requests/hour.

For local processes, configure `GITHUB_TOKEN` or `LEGALIZE_GITHUB_TOKEN` securely in the environment. With GitHub CLI authentication already configured:

```bash
export GITHUB_TOKEN=$(gh auth token)
legalize auth status --json
```

Use direct Git for body search without quota. For path-only discovery, use tree/metadata.

## MCP Patterns

### Connected hosted MCP

The [Sites guide](https://chatgpt.legalize.kr) permits public visits.
Its document tools require the provisioned plugin and a Sites OAuth connection.
Public Site access does not establish public plugin directory distribution.
Personal GitHub key registration is optional. Without a key, retrieval limits or content search restrictions can apply.
A registered key serves only its owner and is not shared with other users.
Users can delete their key on the personal key page.
Other users need a supported installation path in their host app.
Do not change the audience or reuse the owner's credentials to resolve access failures.

Do not send keys in conversation or as tool arguments.
Read the connected tool schemas before use.

### Local stdio MCP

Register `legalize-mcp` as a local stdio MCP server. Ask the agent to call tools rather than scraping pages.

No permanent install:

```json
{
  "mcpServers": {
    "legalize-kr": {
      "command": "uvx",
      "args": ["--from", "legalize-cli[mcp]==0.7.0", "legalize-mcp"]
    }
  }
}
```

Installed command:

```bash
pipx install 'legalize-cli[mcp]==0.7.0'
```

```json
{
  "mcpServers": {
    "legalize-kr": {
      "command": "legalize-mcp"
    }
  }
}
```

The pinned stdio server offers 14 tools:

- Laws: list, full text, article, same-law structural diff, supplementary provisions and search within a law.
  `laws_get`, `laws_article`, `laws_diff`, `laws_supplements`, `laws_supplement` and `laws_search` support the `semantic` argument. MCP 2.0
  uses `version.effective_date_scope: "file"`; CLI 1.0 keeps
  `file_effective_date_only: true`.
- Precedents: list, full text.
- Administrative rules: list, full text.
- Local ordinances: list, full text.
- Search: keyword search across scopes.

MCP 2.0 provides `structuredContent` plus equal JSON text. Inspect `version`,
`source` and `warnings`. For global `search`, also inspect each entry in `outcomes`. `PATH_SEARCH_ONLY`
indicates path-only search, `PARTIAL_SEARCH` indicates missing datasets, and
`SEARCH_INDEX_NOT_SNAPSHOT` means GitHub body search is not a historical snapshot.
An error has `isError: true` and a JSON text `error.code`; `AMBIGUOUS_MATCH`
requires choosing a full public path. Do not supply token or arbitrary local
file paths as MCP arguments.

### Remote MCP through OpenAI Sites

The remote MCP is the [Legalize-KR Sites plugin](https://chatgpt.legalize.kr).
Sites provides 11 tools with MCP 2.0. It lacks `laws_supplements`, `laws_supplement` and `laws_search`.
Sites manages OAuth, access policy, and the provisioned plugin.

Open the [Legalize-KR plugin](https://chatgpt.com/plugins/plugin_asdk_app_sites_bece4cc1921881918529d526f53622fe).
Install the plugin through the host app and connect the account.
Site owners can also use Plugins → Personal → Created by you.
Use the exact MCP URL and OAuth resource that Sites returns.
The public website address does not replace the OAuth resource.
Discovery exposes public schemas. Data calls require a Sites-authenticated user.
Public Site access does not establish public plugin directory distribution.

A personal GitHub key is optional.
Register it at https://chatgpt.legalize.kr/settings with the account connected to the plugin.
Each key serves only its owner and is not shared with other users.
Users can replace or delete their key on that page.
Without a key, request limits or body search restrictions can apply.
If `auto` uses paths, report `PATH_SEARCH_ONLY`.
If `code` requires authentication, report `AUTH_REQUIRED`.
Read `warnings`, `outcomes`, and `source` before answering.
For resource-limit errors, narrow the request or use the local MCP.
Local stdio installation and CLI 1.0 output retain their existing contracts.

## Git Clone Patterns

Set the helper's root in the parent directory. For online preparation choose **one** clone command per needed dataset. Skip existing repositories. A standard bare clone uses the same name with a `.git` suffix.

```bash
export LEGALIZE_LOCAL_ROOT="$PWD"
git clone https://github.com/legalize-kr/legalize-kr.git
git clone https://github.com/legalize-kr/precedent-kr.git
git clone https://github.com/legalize-kr/admrule-kr.git
git clone https://github.com/legalize-kr/ordinance-kr.git

# Alternative for laws without a working tree
git clone --bare https://github.com/legalize-kr/legalize-kr.git
```

Prefer full clones. A shallow history can omit the requested revision. A partial clone may try to download missing objects. The helper conservatively skips both, unreadable repositories and invalid paths. Check the root and dataset name. If both names exist, the unsuffixed directory takes precedence.

For a fixed snapshot, save each SHA and use it in every command. The example reads committed objects from a bare clone. For a regular clone use `$LEGALIZE_LOCAL_ROOT/legalize-kr/.git`. Keep `env -i` and the explicit Git directory in the helper's examples. Inherited variables such as `GIT_DIR` and `GIT_COMMON_DIR` can redirect even `git -C` to another repository.

```bash
git_dir="$LEGALIZE_LOCAL_ROOT/legalize-kr.git"
legalize_snapshot_git() {
  env -i PATH="$PATH" HOME="$HOME" GIT_ALLOW_PROTOCOL=none GIT_NO_LAZY_FETCH=1 GIT_OPTIONAL_LOCKS=0 \
    git --git-dir="$git_dir" "$@"
}
if snapshot=$(legalize_snapshot_git rev-parse --verify HEAD); then
  printf '%s\n' "$snapshot"
  legalize_snapshot_git grep -l -F -e '가상자산사업자' "$snapshot" -- '*.md'
  legalize_snapshot_git log -5 --oneline "$snapshot" -- kr/민법/법률.md
  legalize_snapshot_git show "$snapshot:kr/민법/법률.md"
fi
```

For a comparison, select two revisions from the file log and run `legalize_snapshot_git diff` with both SHAs and the exact path. Check frontmatter dates as well as the log.

Refresh only with permission. For a clean ordinary clone on `main`, check `git status --short --branch`, then `git fetch origin` and inspect `git log origin/main..HEAD`. If no local commits need preserving, use `git merge --ff-only origin/main`.
For a standalone bare clone on `main`, use `git fetch origin refs/heads/main:refs/heads/main` without a force prefix. On rejection, fetch `git fetch origin refs/heads/main` and only after success inspect `git log FETCH_HEAD..refs/heads/main`. A bare clone has no working tree and may lack `origin/main`.
If history was rebuilt or local work exists, preserve the old clone and prepare a separate full clone. Never reset or force-update automatically.

For durable references, prefer source URL, repository path, frontmatter identifiers, and dates over commit SHA alone.
