#!/usr/bin/env python3
"""Recommend an access method for Legalize-KR data."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

CLI_PIN = "legalize-cli[mcp]==0.7.0"
LOCAL_GIT_ENV = {"GIT_ALLOW_PROTOCOL": "none", "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"}
REPOS = {
    "laws": "legalize-kr",
    "precedents": "precedent-kr",
    "admrules": "admrule-kr",
    "ordinances": "ordinance-kr",
}


@dataclass
class Recommendation:
    primary: str
    fallbacks: list[str]
    reasons: list[str]
    example_commands: list[str]
    token_present: bool
    detected_tools: dict[str, bool]


def detect_tools() -> dict[str, bool]:
    return {
        "legalize": shutil.which("legalize") is not None,
        "legalize-mcp": shutil.which("legalize-mcp") is not None,
        "uvx": shutil.which("uvx") is not None,
        "pipx": shutil.which("pipx") is not None,
        "git": shutil.which("git") is not None,
        "rg": shutil.which("rg") is not None,
    }


def local_clone(root: Path, name: str) -> str | None:
    """Return the verified Git directory relative to root, without discovery or fetching."""
    path = root / name
    if not os.path.lexists(path):
        path = root / (name + ".git")
    if not path.is_dir():
        return None
    git_dir = path / ".git" if (path / ".git").exists() else path
    # Git hooks can export GIT_DIR and GIT_COMMON_DIR. Isolate both the probe and the example.
    env = {key: os.environ[key] for key in ("PATH", "HOME") if key in os.environ}
    env.update(LOCAL_GIT_ENV)

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", f"--git-dir={git_dir}", *args], env=env, timeout=2,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )

    try:
        partial = git("config", "--local", "--name-only", "--get-regexp", r"\.(promisor|partialclone|partialclonefilter)$")
        if partial.returncode != 1:
            return None
        head = git("rev-parse", "--is-shallow-repository", "--verify", "HEAD^{tree}")
        if head.returncode == 0 and head.stdout.startswith(b"false\n"):
            return git_dir.relative_to(root).as_posix()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def recommend(
    task: str, scope: str, *, mcp_connected: bool = False, offline: bool = False, latest: bool = False,
) -> Recommendation:
    token_present = bool(os.environ.get("GITHUB_TOKEN") or os.environ.get("LEGALIZE_GITHUB_TOKEN"))
    tools = detect_tools()
    reasons = []

    def result(primary: str, commands: list[str], *fallbacks: str) -> Recommendation:
        return Recommendation(primary, list(fallbacks), reasons, commands, token_present, tools)

    offline = offline or task == "offline"
    scopes = list(REPOS) if scope == "all" else [scope]
    if task == "article" and scope == "all":
        scopes = ["laws"]
    if latest:
        reasons.append("Local freshness is unverified." if offline else
                       "Check freshness against the current upstream ref before claiming a snapshot is latest.")
    configured = os.environ.get("LEGALIZE_LOCAL_ROOT")
    history = task in {"bulk", "history"} or (
        task == "compare" and scope not in {"laws", "all"} and not mcp_connected
    )
    if offline or history or (task == "search" and not latest):
        root = Path(configured) if configured else Path.cwd()
        local = {}
        if tools.get("git") and root.is_absolute() and root.is_dir():
            for dataset in scopes:
                git_dir = local_clone(root, REPOS[dataset])
                if git_dir:
                    local[dataset] = f'"$LEGALIZE_LOCAL_ROOT/{git_dir}"' if configured else git_dir
        missing = [dataset for dataset in scopes if dataset not in local]
        if missing and (configured or offline or local):
            reasons.append("Missing or unverified local datasets: " + ", ".join(missing))
        if offline:
            reasons.append("Use existing Git objects only. Do not run package installers, MCP or remote fallbacks.")
        if local:
            reasons.append("Use Git directly. Record each HEAD separately and verify the requested objects.")
            action = {
                "search": "grep -l -F -e '가상자산사업자' HEAD -- '*.md'",
                "history": "log -10 --oneline HEAD",
                "compare": "log -2 --stat HEAD",
                "list": "ls-tree -r --name-only HEAD",
                "bulk": "ls-tree -r --name-only HEAD",
            }.get(task, "rev-parse HEAD")
            if task in {"article", "single"} and scopes == ["laws"]:
                action = "show HEAD:kr/민법/법률.md"
            flags = " ".join(f"{key}={value}" for key, value in LOCAL_GIT_ENV.items())
            commands = [f'env -i PATH="$PATH" HOME="$HOME" {flags} git --git-dir={path} {action}'
                        for path in local.values()]
            if missing:
                reasons.append("Partial coverage only. Do not infer absence in the other datasets.")
                if not offline and task == "search":
                    reasons.append("If allowed, query missing scopes separately. Check path vs body coverage.")
            return result("git-local", commands)
        if offline or configured or any(os.path.lexists(root / (REPOS[d] + suffix))
                                        for d in scopes for suffix in ("", ".git")):
            reasons.append("Check Git, the absolute parent directory and the requested clones before proceeding.")
            return result("unavailable", [])
        if history:
            if not tools.get("git"):
                reasons.append("Git is required for native history and bulk analysis.")
                return result("unavailable", [])
            reasons.append("With network permission, prepare only missing datasets in an empty directory.")
            return result("git-clone", [f"git clone https://github.com/legalize-kr/{REPOS[d]}.git"
                                        for d in missing])

    if configured:
        reasons.append("CLI and stdio 0.7.0 use LEGALIZE_LOCAL_ROOT when set in their own environment. "
                       "Missing clones can trigger GitHub requests.")
    if mcp_connected:
        reasons.append("Inspect the connected tools and source refs. Confirm Sites or stdio with the host.")
        return result("mcp", [], "legalize-cli", "direct-github")

    if task == "agent" or (tools.get("legalize-mcp") and not tools.get("legalize")):
        reasons.append("Check the host's stdio environment and source refs. Sites cannot read local clones.")
        if tools.get("legalize-mcp"):
            return result("mcp", ["legalize-mcp"], "direct-github")
        if tools.get("uvx"):
            return result("mcp", [f"uvx --from '{CLI_PIN}' legalize-mcp"], "direct-github")
        if tools.get("pipx"):
            return result("mcp", [f"pipx install '{CLI_PIN}'", "legalize-mcp"], "direct-github")
        if not tools.get("legalize"):
            reasons.append("Check the host's Sites plugin and OAuth connection before using remote tools.")
            return result("mcp", [], "direct-github")

    if tools.get("legalize") or tools.get("uvx"):
        command = "legalize" if tools.get("legalize") else f"uvx --from '{CLI_PIN}' legalize"
        if configured and latest:
            command = f"LEGALIZE_LOCAL_ROOT= {command}"
        reasons.append("Check legalize --version before relying on local clones or --offline.")
        if task == "search":
            reasons.append("Check body coverage and fallback warnings." if token_present else
                           "Without a token, remote auto search covers paths only.")
            args = [f"search 가상자산사업자 --in {scope}"]
        elif task == "article" and scope in {"laws", "all"}:
            args = ["laws article 민법 제750조"]
        elif task == "compare" and scope in {"laws", "all"}:
            args = ["laws diff 민법 민법 --date-a 2020-01-01 --date-b 2024-01-01 --mode article"]
        elif task == "single" and scope == "laws":
            args = ["laws get 민법"]
        else:
            args = [f"{d} list --page-size 5" for d in scopes]
        if latest and scope in {"laws", "all"} and task in {"article", "single"}:
            reasons.append("For law in force, use --semantic 시행일자 and check file-level limits.")
        return result("legalize-cli", [f"{command} {arg} --json" for arg in args], "mcp", "direct-github")

    reasons.append("Use the public GitHub repository or API for known paths if network access is allowed.")
    return result("direct-github", [])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--task",
        choices=["single", "article", "search", "compare", "list", "history", "bulk", "offline", "agent"],
        required=True,
    )
    parser.add_argument(
        "--scope",
        choices=["laws", "precedents", "admrules", "ordinances", "all"],
        default="all",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    parser.add_argument("--mcp-connected", action="store_true", help="Legalize-KR tools are available in the current conversation.")
    parser.add_argument("--offline", "--local-only", action="store_true", help="Allow existing local Git data only.")
    parser.add_argument("--latest", action="store_true", help="Require upstream freshness verification.")
    args = parser.parse_args()

    rec = recommend(args.task, args.scope, mcp_connected=args.mcp_connected,
                    offline=args.offline, latest=args.latest)
    if args.json:
        print(json.dumps(asdict(rec), ensure_ascii=False, indent=2))
        return

    print(f"primary: {rec.primary}")
    print(f"fallbacks: {', '.join(rec.fallbacks)}")
    print(f"token_present: {str(rec.token_present).lower()}")
    print("reasons:")
    for reason in rec.reasons:
        print(f"- {reason}")
    print("example_commands:")
    for command in rec.example_commands:
        print(f"- {command}")


if __name__ == "__main__":
    main()
