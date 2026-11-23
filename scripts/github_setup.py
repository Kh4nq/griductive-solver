"""Create the authorized private team resources. Default mode is a dry run."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

OWNER = "Kh4nq"
REPO = f"{OWNER}/griductive-solver"
TITLE = "Griductive Solver — Team"
ROOT = Path(__file__).resolve().parents[1]
ISSUES = {
    "leader": "[LEADER] Foundation, Engine, Controller, puzzles, experiments and integration",
    "logic": "[LOGIC] CNF Encoder, semantic evaluator and extensions",
    "sat": "[SAT] DPLL solver, assumptions, metrics and validation",
    "agent": "[AGENT] Entailment, Hint, trace and uniqueness",
    "gui": "[GUI] Interface, interactions, highlights, playback and demo",
}


def gh(*args: str, json_output: bool = True):
    result = subprocess.run(
        ["gh", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return json.loads(result.stdout) if json_output else result.stdout.strip()


def graphql(query: str, variables: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="griductive-gh-") as directory:
        path = Path(directory) / "request.json"
        path.write_text(json.dumps({"query": query, "variables": variables}), encoding="utf-8")
        result = gh("api", "graphql", "--input", str(path))
    if result.get("errors"):
        raise RuntimeError(str(result["errors"]))
    return result["data"]


def ensure_fields(project: dict) -> dict:
    number = str(project["number"])
    fields = gh("project", "field-list", number, "--owner", OWNER, "--format", "json")["fields"]
    by_name = {item["name"]: item for item in fields}
    desired = {
        "Role": [role.upper() for role in ISSUES],
        "Phase": ["Contract", "First implementation", "Integration", "Tests and notes", "Review"],
    }
    for name, options in desired.items():
        if name not in by_name:
            by_name[name] = gh(
                "project",
                "field-create",
                number,
                "--owner",
                OWNER,
                "--name",
                name,
                "--data-type",
                "SINGLE_SELECT",
                "--single-select-options",
                ",".join(options),
                "--format",
                "json",
            )
        if not set(options) <= {option["name"] for option in by_name[name].get("options", [])}:
            raise RuntimeError(f"Existing {name} field differs. Review it before changing options.")
    status = by_name["Status"]
    if "In Review" not in {option["name"] for option in status["options"]}:
        # Preserve option IDs and existing names; add only the missing review state.
        query = """query($id:ID!) { node(id:$id) { ... on ProjectV2SingleSelectField {
          options { id name color description }
        } } }"""
        options = graphql(query, {"id": status["id"]})["node"]["options"]
        options.append(
            {"name": "In Review", "color": "PURPLE", "description": "Ready for team review"}
        )
        graphql(
            """mutation($input:UpdateProjectV2FieldInput!) {
          updateProjectV2Field(input:$input) {
            projectV2Field { ... on ProjectV2SingleSelectField { id } }
          }
        }""",
            {"input": {"fieldId": status["id"], "singleSelectOptions": options}},
        )
    fields = gh("project", "field-list", number, "--owner", OWNER, "--format", "json")["fields"]
    return {item["name"]: item for item in fields}


def ensure_board_view(project: dict, fields: dict) -> None:
    query = """query($id:ID!) { node(id:$id) { ... on ProjectV2 {
      views(first:100) { nodes { id name layout } }
    } } }"""
    views = graphql(query, {"id": project["id"]})["node"]["views"]["nodes"]
    matches = [view for view in views if view["name"] == "Team board"]
    if len(matches) > 1 or (matches and matches[0]["layout"] != "BOARD_LAYOUT"):
        raise RuntimeError("Existing Team board view differs. Review it before changing it.")
    if not matches:
        graphql(
            """mutation($input:CreateProjectV2ViewInput!) {
          createProjectV2View(input:$input) { __typename }
        }""",
            {
                "input": {
                    "projectId": project["id"],
                    "name": "Team board",
                    "layout": "BOARD_LAYOUT",
                    "configuration": {
                        "visibleFieldIds": [
                            fields[name]["id"] for name in ("Title", "Assignees", "Role", "Phase")
                        ]
                    },
                }
            },
        )


def setup(*, skip_project: bool = False, refresh_bodies: bool = False) -> dict:
    login = gh("api", "user")["login"]
    if login != OWNER:
        raise RuntimeError(f"Expected authenticated account {OWNER}; found {login}.")
    try:
        repo = gh("api", f"repos/{REPO}")
    except RuntimeError as error:
        if "404" not in str(error):
            raise
        gh(
            "repo",
            "create",
            REPO,
            "--private",
            "--description",
            "Student Griductive solver foundation",
            json_output=False,
        )
        repo = gh("api", f"repos/{REPO}")
    if not repo["private"] or not repo["permissions"].get("push"):
        raise RuntimeError("The target repository must be PRIVATE with push permission.")
    project = None
    if not skip_project:
        projects = gh("project", "list", "--owner", OWNER, "--limit", "100", "--format", "json")
        matches = [item for item in projects["projects"] if item["title"] == TITLE]
        if len(matches) > 1:
            raise RuntimeError("Multiple matching Projects exist. Inspect them before proceeding.")
        project = (
            matches[0]
            if matches
            else gh("project", "create", "--owner", OWNER, "--title", TITLE, "--format", "json")
        )
        if project["public"] or project["closed"]:
            raise RuntimeError("The matching Project must already be private and open.")
        gh(
            "project",
            "edit",
            str(project["number"]),
            "--owner",
            OWNER,
            "--visibility",
            "PRIVATE",
            "--description",
            "Five role issues. Contracts live in the repository. Integrate early; record evidence.",
            "--readme",
            f"Start with https://github.com/{REPO}/blob/main/README.md. "
            "Role guides define implementation work. Main issue checklists track phases. "
            "Use incremental PRs with Refs #N; close an issue only when all phases pass.",
            json_output=False,
        )
        gh(
            "project",
            "link",
            str(project["number"]),
            "--owner",
            OWNER,
            "--repo",
            REPO,
            json_output=False,
        )
        fields = ensure_fields(project)
        ensure_board_view(project, fields)
    labels = {
        item["name"]
        for item in gh("label", "list", "--repo", REPO, "--limit", "100", "--json", "name")
    }
    existing = gh(
        "issue",
        "list",
        "--repo",
        REPO,
        "--state",
        "all",
        "--limit",
        "500",
        "--json",
        "number,title,url,assignees",
    )
    urls = {}
    for role, title in ISSUES.items():
        label = f"role:{role}"
        if label not in labels:
            gh(
                "label",
                "create",
                label,
                "--repo",
                REPO,
                "--color",
                "315E85",
                "--description",
                f"{role.upper()} ownership",
                json_output=False,
            )
        matches = [item for item in existing if item["title"] == title]
        if len(matches) > 1:
            raise RuntimeError(f"Multiple issues match {role}. Review them before proceeding.")
        text = (ROOT / f".github/main-issues/{role}.md").read_text(encoding="utf-8")
        text = text.replace(
            "{{PROJECT_URL}}", project["url"] if project else "Project setup is pending."
        )
        with tempfile.TemporaryDirectory(prefix="griductive-issue-") as directory:
            body = Path(directory) / "body.md"
            body.write_text(text, encoding="utf-8")
            if matches:
                issue = matches[0]
                if refresh_bodies:
                    gh(
                        "issue",
                        "edit",
                        str(issue["number"]),
                        "--repo",
                        REPO,
                        "--body-file",
                        str(body),
                        json_output=False,
                    )
            else:
                args = [
                    "issue",
                    "create",
                    "--repo",
                    REPO,
                    "--title",
                    title,
                    "--body-file",
                    str(body),
                    "--label",
                    label,
                ]
                if role == "leader":
                    args += ["--assignee", OWNER]
                url = gh(*args, json_output=False)
                issue = gh("issue", "view", url, "--json", "number,title,url,assignees")
        urls[role] = issue["url"]
        if project:
            items = gh(
                "project",
                "item-list",
                str(project["number"]),
                "--owner",
                OWNER,
                "--limit",
                "500",
                "--format",
                "json",
            )["items"]
            present = next(
                (item for item in items if item.get("content", {}).get("url") == issue["url"]), None
            )
            if not present:
                gh(
                    "project",
                    "item-add",
                    str(project["number"]),
                    "--owner",
                    OWNER,
                    "--url",
                    issue["url"],
                    json_output=False,
                )
                # Initialize only new membership. Preserve team progress on rerun.
                for name, value in (
                    ("Role", role.upper()),
                    ("Phase", "Integration" if role == "leader" else "Contract"),
                    ("Status", "In Progress" if role == "leader" else "Todo"),
                ):
                    gh(
                        "project",
                        "item-edit",
                        str(project["number"]),
                        "--owner",
                        OWNER,
                        "--url",
                        issue["url"],
                        "--field",
                        name,
                        "--value",
                        value,
                        json_output=False,
                    )
    # Configure only merge methods for the new team repo; do not claim branch protection.
    gh(
        "repo",
        "edit",
        REPO,
        "--enable-squash-merge",
        "--enable-merge-commit=false",
        "--enable-rebase-merge=false",
        json_output=False,
    )
    result = {
        "repository": repo["html_url"],
        "project": project["url"] if project else None,
        "project_number": project["number"] if project else None,
        "issues": urls,
    }
    path = ROOT / "docs/github-resources.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Create missing private resources.")
    parser.add_argument(
        "--skip-project", action="store_true", help="Create issues if Project auth is blocked."
    )
    parser.add_argument(
        "--refresh-bodies",
        action="store_true",
        help="Replace matching issue bodies from local files; review progress first.",
    )
    args = parser.parse_args()
    if not args.apply:
        print(f"DRY RUN: verify {OWNER}; ensure PRIVATE {REPO}; ensure PRIVATE {TITLE}.")
        for role, title in ISSUES.items():
            print(f"Ensure {title}; body: .github/main-issues/{role}.md")
        print("Link repo and five issues; set Role/Phase/Status for new items; enable squash only.")
        print("Ensure a Team board view if supported. Preserve existing team progress.")
        print("No Git push, login, permission expansion or collaborator changes are performed.")
        return 0
    try:
        print(
            json.dumps(
                setup(skip_project=args.skip_project, refresh_bodies=args.refresh_bodies), indent=2
            )
        )
    except (RuntimeError, OSError) as error:
        parser.exit(
            1, f"Setup stopped: {error}\nRerun after resolving this blocker. No deletions occur.\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
