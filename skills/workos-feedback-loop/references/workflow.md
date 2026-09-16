# WorkOS feedback workflow

Use this reference while executing a real Ticket Center item.

## 1. Discover new and changed work

Set the fixed helper path once; it remains valid after entering a task worktree:

    WORKOS_TICKET_HELPER="/Users/xiayanghui/Library/Mobile Documents/com~apple~CloudDocs/agent-skills/skills/workos-feedback-loop/scripts/workos_ticket.py"
    python3 "$WORKOS_TICKET_HELPER" list --status submitted
    python3 "$WORKOS_TICKET_HELPER" list --status in_progress
    python3 "$WORKOS_TICKET_HELPER" list --status awaiting_acceptance
    python3 "$WORKOS_TICKET_HELPER" get WF-20260902-ABCDE

Use the ticket `updatedAt` plus the newest comment and event ids/timestamps to distinguish unseen changes from already-reviewed activity. If no durable review cursor exists, inspect all nonterminal tickets sorted by newest update and any recently updated terminal ticket relevant to the request. Never assume that “new feedback” means only a newly created `submitted` ticket.

Confirm before mutation:

- exact id, number, version, status, origin, reporter, assignee, priority, and permissions;
- full requirement body, comments, event history, Agent runs, attachment metadata, source Portal/path, and target version;
- what changed since the last review and who changed it;
- whether another task or Agent already owns the ticket or affected files;
- whether the request authorizes diagnosis, implementation, production release, Knowledge Center publication, or completion.

If a title is ambiguous, use the exact WF number. Do not silently pick one of several matches.

## 2. Reconstruct the problem before choosing a solution

Inspect current source, production version, and the smallest relevant live readback. Write down:

- user and scenario;
- observed result;
- expected result;
- reporter-proposed solution, if any;
- verified facts and remaining assumptions;
- affected Portal, plugin, data, configuration, ACL, or usage boundary;
- testable acceptance condition;
- production and Knowledge Center impact.

The proposed solution is not the requirement. A request such as “hide these records” may actually require a default view, grouping, clearer status, a saved filter, or usage guidance. Preserve the desired outcome while choosing the smallest solution consistent with existing business rules.

Do not treat these as equivalent:

- source contains a fix;
- branch is committed;
- main contains the commit;
- production is running that commit;
- the canonical guide is published and readable;
- an in-app notification record exists for the intended recipient;
- the reporter accepted the behavior.

## 3. Choose a handling lane

### Fast implementation

Use only when the issue is reproducible, expected behavior is unambiguous, the change restores or follows an existing rule, risk is low, and rollback is straightforward. Proceed without asking the reporter to approve routine implementation details.

### Clarification

Use when the page, role, example record, actual result, expected result, or important boundary is unclear. Continue useful read-only diagnosis, post only the minimum blocking questions, and keep the ticket `submitted` or `planned`.

Suggested comment:

    python3 "$WORKOS_TICKET_HELPER" comment WF-... \
      --heading "需要补充的信息" \
      --line "我理解你遇到的问题是：..." \
      --line "目前还不能确定的是：..." \
      --line "我建议的处理方向是：..." \
      --line "请补充具体页面、一个实际例子和希望看到的结果。" \
      --apply

### Business decision

Use when the change alters defaults, record visibility, permissions, data scope, status semantics, deletion, financial/legal state, or a cross-team workflow. Comment with the recommended option, alternatives only when they are genuinely viable, impact, and the decision needed. Do not start implementation until the consequential choice is resolved.

### Non-code handling

Use when evidence identifies configuration, data quality, or a usage misunderstanding rather than a source defect. Apply only authorized, scoped remediation; never mutate a real business record merely to make a test pass. Usage guidance may resolve the ticket without a deployment, but it still requires comment/readback and human acceptance when the reporter's outcome needs confirmation.

## 4. Keep body, comments, and events separate

- Requirement body: the reporter's problem, scenario, and expected outcome. Edit only when the reporter or requirement owner explicitly changes the requirement. The helper's guarded `append` command is for an approved requirement amendment, not progress logs.
- Comments: clarification, proposed solution, acceptance condition, development result, release and usage instructions, guide link, and acceptance feedback.
- Events: automatic audit trail for body, assignment, state, Agent run, and notification-related changes.
- Commits/tests/Agent runs: detailed technical evidence. Summarize only the useful outcome in comments.

Do not post comments for every internal step. Prefer human-useful decision points and read back each created comment.

When an approved requirement amendment must be recorded:

    python3 "$WORKOS_TICKET_HELPER" append WF-... \
      --heading "需求补充（YYYY-MM-DD）" \
      --line "经需求方确认：..." \
      --requirement-change-confirmed \
      --apply

## 5. Start and implement

Derive precise ownership from code before creating a task:

    cd /Users/xiayanghui/Code/youjie-business-portals
    scripts/task-worktree.sh plan <task> --scope <scope> --module <module> \
      --path <repo-path> --resource <type:name>
    scripts/task-worktree.sh start <task> --scope <scope> --module <module> \
      --path <repo-path> --resource <type:name>

Record the chosen solution and acceptance condition as a comment, then begin processing:

    python3 "$WORKOS_TICKET_HELPER" comment WF-... \
      --heading "处理方案与验收条件（YYYY-MM-DD）" \
      --line "问题：..." \
      --line "方案：..." \
      --line "验收条件：..." \
      --line "知识指南影响：是 / 否；原因：..." \
      --apply
    python3 "$WORKOS_TICKET_HELPER" advance WF-... \
      --to in_progress --note "已确认问题和验收条件，开始处理" --apply

Use `--run-id <active-run-id>` for an automated development comment associated with a server-side Agent run. Do not use an absent or completed run to label an automated update as an Agent comment.

During implementation:

- work only in the returned task worktree and declared ownership;
- read the nearest Portal or plugin `AGENTS.md`;
- use focused regression coverage for the reported defect;
- verify allowed and denied real roles independently when permissions or employee actions are affected;
- keep unrelated changes intact and avoid real-record mutation for test setup;
- commit only owned paths, push the task branch, and hand off for serial main integration.

Comment when code is ready while the ticket remains `in_progress`:

    python3 "$WORKOS_TICKET_HELPER" comment WF-... \
      --heading "开发与验证结果（YYYY-MM-DD）" \
      --line "完成：..." \
      --line "验证：..." \
      --line "发布状态：待授权 / 已授权" \
      --apply

Use the guarded body-update command separately only if `targetVersion` itself must be maintained and the authenticated role is authorized.

## 6. Knowledge Center impact gate

Update the canonical WorkOS Knowledge Center guide when a user-visible change affects an entry point, label, step, field, default, filter, permission, workflow, important limitation, or acceptance operation. Normally no guide edit is needed for an internal refactor, invisible monitoring change, or bug fix that restores behavior already documented correctly.

The only editable Academy source is `portals/workos/docs/knowledge-guides/academy/` in `youjie-business-portals`. Never publish from or update the retired Obsidian copy. Before editing or planning publication, run from the repository root:

    node scripts/knowledge-guide-manifest.mjs --check
    node scripts/tutorial-impact-plan.mjs --check

These checks must fail closed on an empty catalog, missing or duplicate stable IDs, same-parent duplicate titles, Frontmatter/manifest drift, version rollback, stale `source_files`, broken internal links, or missing/unsupported images.

For an affected guide:

1. Update the existing canonical GitHub page source rather than creating one page per ticket. Preserve its `guide_id`, `knowledge_space_id`, `knowledge_parent_id`, and `knowledge_node_id`; a file or title rename must keep the stable page identity.
2. Include applicable roles, entry point, steps, rules/permissions, important limitations, and the changed behavior. Add screenshots only when they materially improve the instruction.
3. Increment the SemVer version; never silently change published content under the same version.
4. Re-run both checks, then invoke the installed `youjie-workos:workos-knowledge-publisher` skill for every affected guide. Each read-only plan must resolve the manifest nodeId and show the space, parent, exact page node, version, images, and create/update action; never fall back to title matching when an existing node mapping is absent or stale.
5. Generate all plans before asking. Display the complete stable batch and obtain one explicit confirmation for the batch; do not ask again per guide, upload, publish, or readback step. “发布生产” authorizes the scoped application release, but does not bypass this Knowledge publisher confirmation gate.
6. After apply, read back the exact nodeId, parent, title, publication state, page version, source hash/revision, image count, sync state, and the intended employee role's read access.
7. Append the published node/version and readback evidence to the related feedback and Roadmap records. Keep them open when target-role acceptance is still pending; administrator publication is not employee acceptance.

Prepare the application release and guide publication plans together so the user can review one coherent release package. If an authorized emergency restoration ships first, keep the ticket `in_progress` until the required guide is published and verified.

## 7. Release gate

Release only with explicit current authorization. Before a Portal release verify:

    git status --short
    git fetch origin main
    git rev-parse HEAD
    git rev-parse origin/main

Normal Portal release commands are:

    scripts/portal-release-local.sh qingtian --yes
    scripts/portal-release-local.sh media --yes
    scripts/portal-release-local.sh workos --yes

Run only the affected target. Plugin releases use the repository's guarded plugin release flow.

If main contains unrelated uncommitted work:

1. Never stash, reset, clean, commit, or publish those files as part of the ticket.
2. Prefer coordinating until the integration lane is clean.
3. If the authorized release must proceed and `HEAD` equals `origin/main`, a separate clean clone of that exact commit may run the guarded script from its own main branch. Do not copy uncommitted source. Restore the selected Portal `developmentPath` to the canonical repository afterward and remove the temporary clone recoverably.
4. Re-run the same online and tag readbacks; never weaken or bypass the guarded release script.

## 8. Release, communication, and notification readback

For Portal releases, verify at least:

- `https://qingtianxiangchuang.cn/x/<portal>/version.json` has the expected full commit and `environment=production`;
- `nb portal info <portal> --env qingtian --yes -j` reports the exact enabled Portal and canonical development path;
- `nb portal list --env qingtian --yes -j` keeps the expected default Portal;
- `production/<portal>` equals the release commit and `production-previous/<portal>` is a valid rollback point;
- the reported business behavior works with the intended real role;
- when documentation impact is yes, the canonical guide is published at the expected version and readable by the intended employee role.

For plugin releases, read back installed/enabled version, health, and the relevant business action. HTTP 200 alone is insufficient.

Post one concise release and acceptance comment:

    python3 "$WORKOS_TICKET_HELPER" comment WF-... \
      --heading "已发布，请验收（YYYY-MM-DD）" \
      --line "本次更新：..." \
      --line "现在怎么使用：..." \
      --line "完整指南：<page/version/link，或不涉及并说明原因>" \
      --line "请这样验收：..." \
      --line "当前边界：..." \
      --line "生产版本与回滚点：..." \
      --apply

The comment and status transition may each trigger notifications. Avoid duplicate equivalent comments. When permitted, independently query the in-app notification record and verify intended recipient, event key, unread/delivery state, and ticket link. An action response or log message is not notification delivery evidence.

Before advancing, re-read the ticket and verify that the reporter or another server-authorized human acceptor can open it and has `canAccept` in the employee UI:

    python3 "$WORKOS_TICKET_HELPER" advance WF-... \
      --to awaiting_acceptance --note "功能、指南、生产回读和通知门禁已通过，转入人工验收" --apply

## 9. Acceptance and completion

Prefer the reporter's or authorized acceptor's own UI action. The Agent cannot accept on the employee's behalf.

If a human explicitly confirms acceptance and the authenticated operator is permitted to record it:

    python3 "$WORKOS_TICKET_HELPER" complete WF-... \
      --note "反馈人或授权验收人确认通过" \
      --acceptance-confirmed \
      --apply

If acceptance fails:

    python3 "$WORKOS_TICKET_HELPER" advance WF-... \
      --to in_progress --note "验收未通过：<observed behavior>" --apply

Record the failure evidence in a comment and continue the same ticket. Create a linked/new ticket only when the new request is materially different.

## 10. Stop conditions

Stop dependent work and request direction when:

- the exact ticket cannot be resolved;
- material ambiguity prevents a correct acceptance condition;
- the proposed change conflicts with the verified problem or existing business rule;
- required production or Knowledge Center publication authorization is absent;
- deletion, widened ACL, financial/legal mutation, or another new high-impact scope is required;
- the same optimistic-version conflict repeats after fresh readback;
- the intended employee cannot read the guide or manually accept the ticket;
- acceptance requires human judgment that has not been supplied.
