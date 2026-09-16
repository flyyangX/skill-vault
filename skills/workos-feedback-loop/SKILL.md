---
name: workos-feedback-loop
description: "Process new or changed Youjie WorkOS Ticket Center feedback end to end: read full evidence and history, separate the reported problem from the suggested solution, clarify ambiguity in comments, choose the right handling lane, implement and verify, update affected WorkOS Knowledge Center guides, release only with explicit authorization, notify participants, and complete only after human acceptance. Use for WorkOS 需求与反馈、WF 工单处理、开发闭环、发布跟踪、使用指南同步或验收结单."
---

# WorkOS Feedback Loop

Use this skill as the operating workflow for feedback stored in the WorkOS Ticket Center. Optimize for fast handling without silently changing the reporter's problem, expected outcome, business rules, permissions, or acceptance boundary.

The ticket may require Portal or plugin code, ACL, configuration, production data correction, or usage guidance. Derive the real target from evidence instead of assuming that the WorkOS Portal or the reporter's proposed solution is the implementation target.

## Fixed context

- Source repository: `/Users/xiayanghui/Code/youjie-business-portals`
- Canonical WorkOS Academy source: `portals/workos/docs/knowledge-guides/academy/` in that repository. Its `knowledge-manifest.json` and managed Frontmatter IDs are the authoritative page mapping; the former Obsidian Academy is retired and must not be edited or published.
- NocoBase environment: `qingtian`
- Ticket helper: `scripts/workos_ticket.py` in this skill
- Knowledge publishing: use the installed `youjie-workos:workos-knowledge-publisher` skill when a user-visible change affects a WorkOS Knowledge Center guide
- Repository ownership and release rules remain authoritative. Read the repository root `AGENTS.md` and every nearer `AGENTS.md` before changing source.

Read [references/workflow.md](references/workflow.md) when executing a ticket. It contains the intake, routing, comment templates, documentation gate, release/readback requirements, and commands.

## Operating rules

- Treat feedback as evidence of a problem or desired outcome, not as an automatically approved implementation specification. Record the reporter's suggested solution separately from the verified problem.
- Keep the requirement body for the requirement itself. Put clarification, solution proposals, development progress, checks, release instructions, and acceptance discussion in comments. System-generated state and audit changes belong in events.
- Do not move a ticket to `in_progress` merely because it was read or a clarification comment was posted. Work must have actually started against a sufficiently clear acceptance condition.
- Use the fast lane only when the behavior is reproducible, the expected outcome is unambiguous, the change preserves existing business rules and permissions, and rollback is straightforward.
- Ask only questions that block a correct decision. Continue independent read-only diagnosis while waiting when useful.
- Do not infer implementation, production, Knowledge Center publication, permission, destructive-data, or completion authorization from this skill.

## Required loop

1. Discover both newly submitted and newly changed tickets. Include new comments, body edits, status or assignment changes, acceptance feedback, and stalled active work; do not process only the current `submitted` cards.
2. Resolve the exact ticket and read its full body, comments, events, attachments, Agent runs, version, reporter, assignee, status, target version, source Portal, and source path.
3. Verify the reported behavior against current code and the smallest relevant live read-only evidence. Distinguish source defects, production drift, configuration, ACL, data quality, and usage misunderstanding.
4. State the user scenario, observed result, expected result, reporter-proposed solution, verified evidence, and acceptance condition. Classify the ticket into fast implementation, clarification, business decision, or non-code handling.
5. If material ambiguity remains, post a concise clarification comment and keep the ticket `submitted` or `planned`. If the change would alter defaults, visibility, permissions, data scope, workflow, deletion, or another business rule, present a recommended option and its impact before implementation.
6. When implementation actually starts, derive Portal/module/path/resource ownership, create one task worktree with `scripts/task-worktree.sh start`, post the diagnosis and acceptance condition as a comment, and move the exact ticket to `in_progress`.
7. Make the smallest coherent change and assess Knowledge Center impact. Update the canonical guide in the same delivery when the user-visible entry, steps, fields, defaults, permissions, workflow, limitations, or acceptance operation changes. Internal refactors and invisible fixes that restore already-documented behavior normally need no guide edit.
8. Run focused checks, real-role permission checks when relevant, commit, push, hand off, and integrate through the repository's serial main lane. Comment with human-useful results; keep verbose technical logs in commits, tests, or Agent runs. Code ready but not released remains `in_progress`.
9. Release only with explicit current authorization. When guides are affected, run the full GitHub manifest and impact checks, prepare every read-only publication plan, and include them in one release package; `youjie-workos:workos-knowledge-publisher` requires one explicit confirmation for the complete stable batch before apply. Verify production code, rollback point, business behavior, exact guide node/version/publication/access, and notification delivery independently.
10. Post one release comment that explains what changed, how to use it, the canonical guide link, how to accept or reject, and material limitations. Advance to `awaiting_acceptance` only after every required code, guide, live-readback, access, and notification gate passes.
11. Mark `completed` only after the reporter or another server-authorized human acceptor explicitly passes acceptance. The Agent must not substitute for the employee. Failed acceptance returns the same ticket to `in_progress` with the observed evidence.

## State discipline

- `submitted` or `planned`: intake, diagnosis, clarification, or decision is still pending; a comment alone does not start work.
- `submitted` or `planned` → `in_progress`: implementation or non-code remediation has actually started against a clear acceptance condition.
- `in_progress`: diagnosis, implementation, documentation, release, notification, or production readback is incomplete.
- `awaiting_acceptance`: all required production and Knowledge Center updates are live, business/read-access evidence is recorded, and a real authorized employee can accept or reject.
- `awaiting_acceptance` → `completed`: explicit human acceptance is present.
- Failed acceptance → `in_progress`: record the new evidence and continue the same ticket.

The Agent must never automatically cross the `awaiting_acceptance → completed` boundary. A build, HTTP 200, visible button, saved toast, deployment, notification API success, or Agent judgment is not human acceptance.

## Communication and notification discipline

- Prefer one useful comment per decision point: clarification, proposal approval, code ready, released/requesting acceptance, or failed acceptance. Do not send a comment for every tool call or test.
- Comment and status actions may both notify participants; avoid repeated equivalent updates. Exclude the actor and rely on stable event keys or server deduplication when available.
- Relevant recipients normally include the reporter, assignee, authorized acceptor, and explicitly mentioned participants. Do not broaden notifications to unrelated employees merely because a guide changed.
- Read back the created comment or event. For material updates, independently verify the in-app notification recipient, event key, unread/delivery state, and ticket link when the current role permits it.
- Before requesting acceptance, verify the reporter or authorized acceptor can see the ticket and has `canAccept` in the real employee UI. Treat a missing manual acceptance action as a product defect, not as permission for an administrator or Agent to accept on the employee's behalf.

## Production and data boundaries

- Ticket mutations are limited to the exact resolved ticket and must use optimistic version checks where supported plus immediate readback.
- Do not delete tickets or business records in this workflow.
- Do not rewrite a reported business record merely to hide a UI, filter, or permission defect.
- Portal releases use `scripts/portal-release-local.sh <affected-portal> --yes` from a clean, synchronized `main`. Plugin releases use the repository's guarded plugin release flow.
- Never stash, reset, or absorb unrelated dirty work to satisfy a release gate. Release only affected targets.
- An authorized emergency restoration may precede a guide update, but the ticket remains `in_progress` until the required guide is published and verified.

## Handoff result

Always report:

- ticket number, original problem, chosen handling lane, and final status;
- verified root cause, affected target, and why the solution does not change the requirement's meaning;
- commit, changed scope, and checks;
- release version and rollback point, when released;
- Knowledge Center impact, canonical GitHub source, guide node/page/version/link, manifest and publication readback, or the reason no guide change was needed;
- live business, employee-role, comment, and notification readback;
- who can accept and what remains before completion.
