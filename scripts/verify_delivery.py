"""Read-only verification of the private remote delivery at the current main commit."""

import base64
import json
import subprocess

from github_setup import ISSUES, OWNER, REPO, ROOT, TITLE, gh, graphql


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8").strip()


def verify() -> dict:
    resources = json.loads((ROOT / "docs/github-resources.json").read_text())
    if gh("api", "user")["login"] != OWNER:
        raise RuntimeError("The authenticated account must be Kh4nq.")
    repo = gh("api", f"repos/{REPO}")
    assert repo["private"] and repo["default_branch"] == "main"
    assert repo["allow_squash_merge"] and not repo["allow_merge_commit"]
    assert not repo["allow_rebase_merge"]
    assert git("branch", "--show-current") == "main"
    local_head = git("rev-parse", "HEAD")
    remote_head = git("ls-remote", "origin", "refs/heads/main").split()[0]
    api_head = gh("api", f"repos/{REPO}/git/ref/heads/main")["object"]["sha"]
    assert local_head == remote_head == api_head, "Local and remote main heads differ."
    files = [
        "README.md",
        "CONTRIBUTING.md",
        "AGENTS.md",
        "docs/interfaces.md",
        "src/griductive/domain/models.py",
        "src/griductive/domain/contracts.py",
        "src/griductive/game/engine.py",
        "src/griductive/application/controller.py",
        "docs/implementation-status.md",
        "docs/github-setup.md",
        *[f"docs/tasks/{role}.md" for role in ("leader", "logic", "sat", "agent", "gui")],
    ]
    for path in files:
        remote = gh("api", f"repos/{REPO}/contents/{path}?ref={local_head}")
        content = base64.b64decode(remote["content"]).decode("utf-8")
        assert content.rstrip() == git("show", f"{local_head}:{path}"), path
    number = str(resources["project_number"])
    project = gh("project", "view", number, "--owner", OWNER, "--format", "json")
    assert project["title"] == TITLE and not project["public"]
    assert project["url"] == resources["project"]
    detail = graphql(
        """query($id:ID!) { node(id:$id) { ... on ProjectV2 {
      repositories(first:100) { nodes { nameWithOwner } }
        views(first:20) { nodes { name layout
          verticalGroupByFields(first:20) {
            nodes { ... on ProjectV2SingleSelectField { name } }
          }
        } }
    } } }""",
        {"id": project["id"]},
    )["node"]
    assert REPO in {item["nameWithOwner"] for item in detail["repositories"]["nodes"]}
    board_views = [view for view in detail["views"]["nodes"] if view["name"] == "Team board"]
    assert len(board_views) == 1 and board_views[0]["layout"] == "BOARD_LAYOUT"
    assert "Status" in {field["name"] for field in board_views[0]["verticalGroupByFields"]["nodes"]}
    items = gh(
        "project", "item-list", number, "--owner", OWNER, "--limit", "500", "--format", "json"
    )["items"]
    fields = gh("project", "field-list", number, "--owner", OWNER, "--format", "json")["fields"]
    status = next(item for item in fields if item["name"] == "Status")
    assert {"Todo", "In Progress", "In Review", "Done"} <= {
        item["name"] for item in status["options"]
    }
    checked_issues = {}
    for role, url in resources["issues"].items():
        matches = [item for item in items if item.get("content", {}).get("url") == url]
        assert len(matches) == 1, f"Missing or duplicate Project membership: {role}"
        item = matches[0]
        assert item["role"] == role.upper()
        assert item["status"] == ("In Progress" if role == "leader" else "Todo")
        assert item["phase"] == ("Integration" if role == "leader" else "Contract")
        issue = gh("issue", "view", url, "--json", "number,title,assignees,labels,body")
        assert issue["title"] == ISSUES[role]
        assert [value["login"] for value in issue["assignees"]] == (
            [OWNER] if role == "leader" else []
        )
        assert f"role:{role}" in {value["name"] for value in issue["labels"]}
        assert f"docs/tasks/{role}.md" in issue["body"]
        assert resources["project"] in issue["body"]
        checked_issues[role] = url
    return {
        "repository": repo["html_url"],
        "visibility": "PRIVATE",
        "branch": "main",
        "verified_commit": local_head,
        "retrieved_files": files,
        "project": project["url"],
        "project_visibility": "PRIVATE",
        "project_views": detail["views"]["nodes"],
        "project_repo_link": REPO,
        "issues": checked_issues,
        "squash_only": True,
    }


if __name__ == "__main__":
    result = verify()
    output = ROOT / ".local/delivery-verification.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
