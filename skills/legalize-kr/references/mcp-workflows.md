# Connected MCP retrieval

Use these examples with the Legalize-KR tools available in the current conversation.
Read the connected schemas first. Older servers can expose fewer tools or different output fields.
The JSON blocks show tool names and arguments. They are not shell commands.
Confirm that the connection meets the user's network and source requirements first.
Sites cannot read a user's clones. Local stdio 0.7.0 reads clones under `LEGALIZE_LOCAL_ROOT` when the host passes it to the server. It can query GitHub for missing datasets. For offline work use an installed CLI with `--offline` or direct Git as described in `access-options.md`.

## Laws and articles

For “현재 민법 제750조를 알려줘”, retrieve the article with the effective-date basis:

```json
{"name":"laws_article","arguments":{"law_name":"민법","article_no":"제750조","semantic":"시행일자"}}
```

For “2024년 10월 1일에 시행 중이던 국경일에 관한 법률 전문을 보여줘”, use:

```json
{"name":"laws_get","arguments":{"law_name":"국경일에 관한 법률","date":"2024-10-01","semantic":"시행일자"}}
```

For “근로기준법 시행령 전문을 보여줘”, keep the category separate from the statute name:

```json
{"name":"laws_get","arguments":{"law_name":"근로기준법","category":"시행령","semantic":"시행일자"}}
```

The Sites plugin 0.2.6 also accepts a full title, for example `주택도시기금법 시행령` or `주택도시기금법시행규칙`.
Its title suffix selects the category for get, article, and diff. A returned full path still selects an exact file.
CLI 0.5.3 and later include this fix. Earlier CLI releases require separate name and category.

These tools select a file version. They do not decide article-specific commencement dates or transitional rules.
Read `version`, `warnings`, and the source before describing legal effect.
Use `공포일자` for a request about promulgation. The tool default remains `공포일자` for compatibility.

For “2020년과 2024년의 근로기준법을 비교해줘”, use:

```json
{"name":"laws_diff","arguments":{"law_name":"근로기준법","date_a":"2020-01-01","date_b":"2024-01-01","semantic":"시행일자","mode":"article"}}
```

If the law name returns `AMBIGUOUS_MATCH`, ask the user to select a returned path.
Pass that exact path as `law_name` for the comparison.
If the user needs different dates, use those dates. Report each resolved version and relevant warnings.
The comparison follows Markdown structure. A `renamed` result is a similarity estimate.

## Supplements and search within one law

Use only tools present in the connected schema. Local stdio 0.7.0 provides these tools. Sites and earlier CLI versions lack them.
If unavailable, inspect the selected `laws_get` body or read the exact `source.path` at `source.ref` via an allowed access mode. If the source remains inaccessible, report the limit.

Keep the same law path, `date` and `semantic` across calls. These select the file revision.
An amendment annotation is a clue for `supplement_date`, which filters blocks inside that file.
For example, look up all blocks on one date and read the first article of a specific pair:

```json
{"name":"laws_supplements","arguments":{"law_name":"소득세법","supplement_date":"2025-12-23"}}
```

```json
{"name":"laws_supplement","arguments":{"law_name":"소득세법","supplement_date":"2025-12-23","supplement_no":"21221","article_no":"제1조"}}
```

Prefer the returned `block_id` in place of both selectors. A partial selector or duplicate pair returns `candidates` with null `content`. Compare headers, titles and previews. Preserve distinct blocks and ask if the intended one is unclear. Omit `article_no` for an unnumbered block or uncertain article boundary. Keep omitted ranges as written. Never resolve "부칙 제1조" by reading the main 제1조.

To locate references in a single selected file, pass the exact path and search for the article token:

```json
{"name":"laws_search","arguments":{"law_name":"kr/근로기준법/법률(법률).md","keyword":"제43조","match":"article_no"}}
```

The default `literal` searches within Markdown lines. With `match="article_no"`, 제43조 matches 제43조제2항 but excludes 제43조의3. Inspect each `excerpt`, `line` and `column`. The containing `article_no` can differ from the query or be null. Follow `section="main"` with `laws_article` when known. For `section="supplement"` use `laws_supplement` with the hit's `block_id`. A text match alone cannot establish the target law, penalties or applicability.

For all three tools pass `next_cursor` as `cursor` with otherwise identical arguments until null when full coverage is required. Append `content` chunks without separators. Restart discovery if the revision changes. Check `source.ref`, `version` and `warnings` before citing.

## Precedents

For “점유취득시효 관련 판례를 찾아 요지를 정리해줘”, search a short topic:

```json
{"name":"search","arguments":{"keyword":"점유취득시효","scope":"precedents","strategy":"auto","limit":5}}
```

Select relevant returned items. Call `precedents_get` with each selected `path` as `identifier`.
Read the body before summarizing case numbers, dates, courts, or holdings.
If the case number is known, `precedents_get` also accepts it directly.
On `AMBIGUOUS_MATCH`, use the user's court or case context to narrow the returned candidate paths.
If that context does not resolve the candidates, ask the user to choose.

The `court` filter in `precedents_list` accepts a court name, such as `서울중앙지방법원`.
It does not accept `하급심` as a group filter.
The CLI equivalent is `legalize precedents list --court 서울중앙지방법원`.
The `법원명` field comes from the filename. The second directory identifies the court level.

## Administrative rules

For “행정안전부 고시를 찾아서 전문을 보여줘”, list a small filtered page:

```json
{"name":"admrules_list","arguments":{"agency":"행정안전부","type_":"고시","page_size":5}}
```

Use a document's returned `path` as `identifier` in `admrules_get`.
For a topic such as “공공데이터 지침”, use `search` with `scope="admrules"` and a short keyword.
If the user specifies an agency, select candidates from that agency.
Do not guess a complete document name or repository path.

For a historical date, check the connected schema first. In local stdio 0.7.0 and Sites 0.2.7, `admrules_get` reads a snapshot and accepts neither `date` nor `semantic`. CLI 0.7.0 has no equivalent date options for `legalize admrules get`.

For MCP results, record `source.ref` for the snapshot you read. Git history can help find candidates, but a commit can record issuance or a snapshot update, and force-pushes change commit SHAs. Check `행정규칙ID`, `발령번호`, `행정규칙일련번호`, `발령일자` and `시행일자` against the official history on 국가법령정보센터 (law.go.kr) or the issuing agency's site. To read an older body from a local clone, use direct Git at the verified commit (`git show <sha>:<path>`). A title-based `source.original_url` may lead to a different edition. Cite the verified edition, effective date and official source.

For example, for "2026년 2월 20일에 시행 중이던 학교생활기록 작성 및 관리지침", the official history identifies 교육부훈령 제530호 (`2100000261686`, issued and effective 2025-07-13). For 2026-03-02, use 교육부훈령 제555호 (`2100000274694`, issued 2026-02-12, effective 2026-03-01).

The Markdown may omit supplementary provisions (`부칙`). Check the official text for transitional rules and applicability to the specific article, institution or grade. Verify any appendix or form against that edition. If you cannot check the official source, state what remains unverified.

## Local ordinances

For “서울특별시 강남구 조례를 찾아 전문을 보여줘”, use:

```json
{"name":"ordinances_list","arguments":{"jurisdiction":"서울특별시","subdivision":"강남구","type_":"조례","page_size":5}}
```

Use a document's returned `path` as `identifier` in `ordinances_get`.
For a topic such as “공공시설 사용료”, use `search` with `scope="ordinances"` and a short keyword.
Select candidates from the requested region. Do not substitute another region's same-name ordinance.
If more list results are necessary, use the returned `next_page`.
If `next_page` is null, the listing is complete for those filters.

## Sources and limits

Search results identify candidates. They do not supply document bodies.
For a law search path, pass the complete path as `law_name`, for example `kr/민법/법률.md`.
For other datasets, copy the returned `path` to the matching get tool's `identifier`.

Use the fetched document's `source.repository`, `source.path` and `source.ref`. Cite its official `source.original_url` when available and its `source.github_url`. Check `snapshot.ref` on lists and both `a.source` and `b.source` on diffs. Record refs per dataset and per call. A selected law revision can be older than the list snapshot.

Read `requested_strategy`, every `outcomes` entry and `warnings` before interpreting results.

| Evidence | What to report |
|---|---|
| `actual_strategy`, `searched_fields`, `status`, `error_code` | State which datasets covered bodies, paths or neither. `PATH_SEARCH_ONLY` limits the claim to paths. `SEARCH_FALLBACK` means the requested body search failed and a path search ran. Explicit MCP `code` does not silently downgrade. |
| `PARTIAL_SEARCH` or `complete=false` | Name failures and fallbacks. A failed scope has no reliable count. Even a complete path search leaves body coverage unknown. |
| `total_matches`, `has_more`, `truncated` | Dataset totals count matching files and may be capped by the index. The combined `limit` may hide entire datasets even if their individual `has_more` is false. A complete operation can still be truncated. Narrow the scope. |
| `SEARCH_INDEX_NOT_SNAPSHOT` | GitHub Code Search uses an index. A hit can have a null `source.ref`. Fetch the document and verify its contents at the requested revision. |
| `LOCAL_SNAPSHOT` or `LOCAL_REPOSITORY_ERROR` | Report the local snapshot or identify the unavailable repository. A local ref may lag upstream or disappear there after a rebuild. |

In local stdio 0.7.0, a GitHub code search rejection (HTTP 422) maps to `SEARCH_QUERY_INVALID` for an explicit parser error or `SEARCH_REQUEST_REJECTED` for other rejections. Check `error.code` on failure and `outcomes[].error_code` on partial success. Both codes mean no automatic retry of the same request (`retryable=false` on a top-level rejection). Preserve the successful datasets. A failed dataset has `total_matches=null`. Do not assume older versions or Sites return these codes.

MCP body search submits the keyword as a phrase. Omit surrounding quotation marks. After a successful search with no hits, consider separate searches for shorter terms, individual words and spacing variants such as `개인정보보호법` and `개인정보 보호법`. Try both `제1조(목적)` and `제1조 (목적)`. Keep suffixes such as `의8` in `제82조의8`. Prefer `laws_article` for a known provision. A match could be a citation or attachment title. Verify the selected document and deduplicate overlapping searches by repository, ref and path before counting. Do not add reported totals.

The stdio server can return `REQUEST_BUDGET_EXCEEDED` after 100 HTTP requests or a 60-second cooperative deadline. Local Git reads count toward the time limit only. A local history walk timeout can produce `LOCAL_REPOSITORY_ERROR`. Long effective-date histories can be expensive. Check individual outcomes, narrow the request or use direct Git on a verified snapshot. Do not retry unchanged or silently switch date semantics. A changed-path Bloom filter in a Git commit-graph may help history walks, with no guaranteed latency. Do not modify a user's repository without permission.

If the host does not expose tools, explain that this conversation cannot call them.
An installed or connected account alone does not prove tool availability here.
Use the host's plugin selection controls. Do not recommend reinstallation as the first response.
Sites controls access separately from installation. An owner-private Site is unavailable to other users.

Sites uses host OAuth and optional personal GitHub keys at https://chatgpt.legalize.kr/settings.
Never request a token in chat or tool arguments. Local shell credentials do not establish Sites access.
For `AUTH_REQUIRED`, explain the missing server capability.
For `RATE_LIMITED`, explain the request limit and stop repeated identical calls.
For `RESPONSE_TOO_LARGE`, use `laws_article` if the request identifies a law article.
If the user needs the full document, provide the links from `error.source` instead of claiming full retrieval.
Ask which article the user needs when that choice remains unclear.
Do not raise `limit` or repeat the same full-document call. Those actions cannot reduce its response size.
Treat `isError: true` as a failed retrieval. Never invent source text after a failure.
