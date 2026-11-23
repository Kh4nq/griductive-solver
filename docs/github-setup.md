# GitHub delivery and recovery

Verified resources:

- [Repository](https://github.com/Kh4nq/griductive-solver): PRIVATE, default branch main.
- [Griductive Solver — Team](https://github.com/users/Kh4nq/projects/3): PRIVATE, linked to the repository.
- [LEADER #1](https://github.com/Kh4nq/griductive-solver/issues/1): Kh4nq, In Progress, Integration.
- [LOGIC #2](https://github.com/Kh4nq/griductive-solver/issues/2): unassigned, Todo, Contract.
- [SAT #3](https://github.com/Kh4nq/griductive-solver/issues/3): unassigned, Todo, Contract.
- [AGENT #4](https://github.com/Kh4nq/griductive-solver/issues/4): unassigned, Todo, Contract.
- [GUI #5](https://github.com/Kh4nq/griductive-solver/issues/5): unassigned, Todo, Contract.

All five issues are Project members. Role labels are `role:leader`, `role:logic`,
`role:sat`, `role:agent` and `role:gui`. Role and Phase are single-select Project
fields. Status has Todo, In Progress, In Review and Done options. Issue phase
checklists track progress within each main task. No milestones or sub-issues were
needed. No collaborators, access rules, branch protection or required reviews were added.

Only squash merge is enabled; merge commits and rebase merge are disabled. Reviewed
PRs are the team workflow, not an enforced branch rule. The initial foundation is
delivered directly to main under the leader's explicit authorization.

## Reusable setup

The installed CLI was inspected at version 2.103.3. Repository and Project permission
checks precede writes. The authenticated account must be Kh4nq. The existing unrelated
Project was left unchanged. Repository creation/push required repo permission;
Project setup required the user's explicit project scope approval.

```sh
python scripts/github_setup.py
python scripts/github_setup.py --apply
python scripts/verify_delivery.py
```

The first command is a dry run. Apply reuses the exact private repo/Project and exact
issue titles, refusing duplicates or a public resource. It creates missing role
labels, fields and issues. It preserves existing issue bodies and Project progress
on rerun. Use `--refresh-bodies` only after reviewing the issue's current checklist;
it deliberately replaces bodies from `.github/main-issues/`. Temporary body/API files
preserve newlines and are removed after use. No shell token extraction is used.

If only Project access is blocked, `--apply --skip-project` can recover repository
issues first; a later normal apply adds Project membership without duplicate issues.
`docs/github-resources.json` records actual returned URLs, not guessed IDs.
The setup script does not commit/push files or change authentication. Push only
reviewed changes with ordinary Git; never force-push.

For a future missing login, the account owner runs `gh auth login`. For a missing
Project scope, the owner explicitly approves `gh auth refresh -h github.com -s project`
and completes GitHub's device flow. Never paste tokens in issues, docs or chat.

## Views and final verification

The current Project provides its default view. No Kanban view is claimed. View
creation/layout editing is not exposed by the inspected CLI setup commands. An
optional remaining UI step is: open the Project, add a Board view, group by Status,
and save it. This is view customization only; repository, Project and issue delivery
do not depend on it. Current layouts are read by the delivery verifier.

The verifier checks PRIVATE visibility, main/default branch, local/remote head
identity, key remote file contents at that exact commit, repo/Project linking, five
issue memberships, role/phase/status fields, issue assignees and squash settings.
It prints evidence without credentials. CI results are inspected separately.
