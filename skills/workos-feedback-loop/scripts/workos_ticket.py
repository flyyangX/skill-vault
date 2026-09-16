#!/usr/bin/env python3
"""Small, auditable client for the WorkOS Ticket Center feedback loop."""

from __future__ import annotations

import argparse
import copy
import html
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_ENV_FILE = Path.home() / ".config/nocobase/instances/qingtian.env"
TICKET_ORIGINS = ("manual", "ai_assisted", "developer_plan", "agent")
TICKET_STATUSES = (
    "submitted",
    "planned",
    "in_progress",
    "awaiting_acceptance",
    "completed",
    "closed",
)


def fail(message: str) -> None:
    raise SystemExit(message)


def load_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        fail(f"Environment file not found: {path}")
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key.strip()] = value
    if not values.get("NOCOBASE_URL") or not values.get("NOCOBASE_TOKEN"):
        fail(f"NOCOBASE_URL or NOCOBASE_TOKEN is missing from {path}")
    return values


def unwrap(payload: Any) -> Any:
    result = payload
    if isinstance(result, dict) and "data" in result:
        result = result["data"]
    if isinstance(result, dict) and "data" in result:
        result = result["data"]
    return result


class TicketClient:
    def __init__(self, env_file: Path):
        env = load_env(env_file)
        self.base_url = env["NOCOBASE_URL"].rstrip("/") + "/api"
        self.token = env["NOCOBASE_TOKEN"]

    def action(self, name: str, body: dict[str, Any]) -> Any:
        request = urllib.request.Request(
            f"{self.base_url}/ticketCenter:{name}",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return unwrap(json.load(response))
        except urllib.error.HTTPError as error:
            body_text = error.read().decode("utf-8", errors="replace")
            fail(f"ticketCenter:{name} HTTP {error.code}: {body_text}")
        except urllib.error.URLError as error:
            fail(f"ticketCenter:{name} request failed: {error.reason}")

    def list(self, values: dict[str, Any]) -> dict[str, Any]:
        return self.action("listTickets", {"page": 1, "pageSize": 100, **values})

    def detail(self, ticket_id: str | int) -> dict[str, Any]:
        return self.action("getTicket", {"ticketId": ticket_id})

    @staticmethod
    def hydrate_people(
        detail: dict[str, Any],
        listing_ticket: dict[str, Any],
    ) -> dict[str, Any]:
        ticket = detail.get("ticket")
        if not isinstance(ticket, dict):
            return detail
        for key in ("reporter", "assignee"):
            if not ticket.get(key) and isinstance(listing_ticket.get(key), dict):
                ticket[key] = listing_ticket[key]
        return detail

    def find_listing_ticket(self, reference: str) -> list[dict[str, Any]]:
        candidates: dict[str, dict[str, Any]] = {}
        for values in ({"keyword": reference}, {"keyword": reference, "origin": "developer_plan"}):
            result = self.list(values)
            for ticket in result.get("rows", []):
                candidates[str(ticket["id"])] = ticket
        return list(candidates.values())

    def resolve(self, reference: str) -> dict[str, Any]:
        if reference.isdigit():
            detail = self.detail(reference)
            ticket = detail.get("ticket", {})
            candidates = self.find_listing_ticket(str(ticket.get("number") or reference))
            match = next(
                (item for item in candidates if str(item.get("id")) == str(reference)),
                None,
            )
            return self.hydrate_people(detail, match or {})
        candidates = self.find_listing_ticket(reference)
        exact = [
            ticket
            for ticket in candidates
            if ticket.get("number") == reference or ticket.get("title") == reference
        ]
        if len(exact) != 1:
            matches = [ticket.get("number") for ticket in candidates]
            fail(f"Expected one exact ticket for {reference!r}; matches: {matches}")
        return self.hydrate_people(self.detail(exact[0]["id"]), exact[0])


def output(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def display_user(value: Any) -> dict[str, Any] | None:
    """Return identity needed for ticket ownership without account/contact fields."""
    if not isinstance(value, dict):
        return None
    result: dict[str, Any] = {}
    if value.get("id") is not None:
        result["id"] = str(value["id"])
    for key in ("nickname", "displayName", "fullName", "name"):
        if value.get(key):
            result["name"] = value[key]
            break
    return result or None


def safe_url(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    parts = urllib.parse.urlsplit(value)
    if parts.scheme not in {"http", "https"}:
        return value if not parts.scheme and len(value) <= 500 else None
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def collect_attachments(document: Any) -> list[dict[str, Any]]:
    """Extract useful attachment/link metadata without dumping the raw document."""
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    def visit(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                visit(item)
            return
        if not isinstance(value, dict):
            return
        node_type = str(value.get("type") or "")
        attrs = value.get("attrs")
        attrs = attrs if isinstance(attrs, dict) else {}
        has_asset = node_type in {"image", "file", "attachment"} or any(
            attrs.get(key)
            for key in ("fileId", "storageId", "downloadUrl", "src", "url", "href")
        )
        if has_asset:
            item: dict[str, Any] = {"type": node_type or "asset"}
            for key in ("id", "fileId", "storageId", "name", "fileName", "title", "alt", "mimeType", "size"):
                if attrs.get(key) is not None:
                    item[key] = attrs[key]
            for key in ("downloadUrl", "src", "url", "href"):
                cleaned = safe_url(attrs.get(key))
                if cleaned:
                    item["url"] = cleaned
                    break
            marker = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
            if marker not in seen:
                seen.add(marker)
                found.append(item)
        for child in value.values():
            visit(child)

    visit(document)
    return found


def ticket_summary(ticket: dict[str, Any]) -> dict[str, Any]:
    allowed = (
        "id",
        "number",
        "title",
        "type",
        "origin",
        "status",
        "priority",
        "roadmapStage",
        "targetVersion",
        "sourcePortal",
        "sourcePath",
        "plainText",
        "reporterId",
        "assigneeId",
        "submittedAt",
        "startedAt",
        "acceptanceRequestedAt",
        "completedAt",
        "closedAt",
        "resolution",
        "version",
        "createdAt",
        "updatedAt",
    )
    result = {key: ticket[key] for key in allowed if ticket.get(key) is not None}
    if "id" in result:
        result["id"] = str(result["id"])
    for key in ("reporter", "assignee"):
        user = display_user(ticket.get(key))
        if user:
            result[key] = user
    return result


def activity_summary(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    allowed = (
        "id",
        "type",
        "eventType",
        "status",
        "fromStatus",
        "toStatus",
        "summary",
        "note",
        "plainText",
        "content",
        "text",
        "result",
        "error",
        "createdAt",
        "updatedAt",
        "startedAt",
        "finishedAt",
        "occurredAt",
    )
    result = {
        key: value[key]
        for key in allowed
        if isinstance(value.get(key), (str, int, float, bool))
    }
    if "id" in result:
        result["id"] = str(result["id"])
    for key in ("author", "creator", "actor", "user", "reporter", "assignee"):
        user = display_user(value.get(key))
        if user:
            result[key] = user
    return result


def sanitized_detail(detail: dict[str, Any]) -> dict[str, Any]:
    ticket = detail.get("ticket")
    if not isinstance(ticket, dict):
        fail("Ticket detail response is missing ticket data")
    result: dict[str, Any] = {
        "ticket": ticket_summary(ticket),
        "attachments": collect_attachments(ticket.get("documentJson")),
    }
    for key in ("comments", "events", "agentRuns"):
        values = detail.get(key)
        if isinstance(values, list):
            result[key] = [activity_summary(value) for value in values]
    permissions = detail.get("permissions")
    if isinstance(permissions, dict):
        result["permissions"] = {
            key: bool(permissions[key])
            for key in (
                "canEdit",
                "canComment",
                "canAccept",
                "canApproveAgentExecution",
                "canMaintain",
            )
            if permissions.get(key) is not None
        }
    return result


def append_document(
    ticket: dict[str, Any],
    heading: str,
    lines: list[str],
) -> tuple[dict[str, Any], str]:
    document = ticket.get("documentJson")
    if not isinstance(document, dict) or document.get("type") != "doc":
        document = {"type": "doc", "content": []}
    else:
        document = copy.deepcopy(document)
    content = document.get("content")
    if not isinstance(content, list):
        content = []
        document["content"] = content
    content.append(
        {
            "type": "heading",
            "attrs": {"level": 2},
            "content": [{"type": "text", "text": heading}],
        }
    )
    content.extend(
        {"type": "paragraph", "content": [{"type": "text", "text": line}]}
        for line in lines
    )
    safe_html = str(ticket.get("safeHtml") or "")
    safe_html += f"<h2>{html.escape(heading)}</h2>"
    safe_html += "".join(f"<p>{html.escape(line)}</p>" for line in lines)
    return document, safe_html


def comment_document(
    heading: str | None,
    lines: list[str],
) -> tuple[dict[str, Any], str]:
    content: list[dict[str, Any]] = []
    safe_html = ""
    if heading:
        content.append(
            {
                "type": "heading",
                "attrs": {"level": 3},
                "content": [{"type": "text", "text": heading}],
            }
        )
        safe_html += f"<h3>{html.escape(heading)}</h3>"
    content.extend(
        {"type": "paragraph", "content": [{"type": "text", "text": line}]}
        for line in lines
    )
    safe_html += "".join(f"<p>{html.escape(line)}</p>" for line in lines)
    return {"type": "doc", "content": content}, safe_html


def readback_summary(detail: dict[str, Any]) -> dict[str, Any]:
    ticket = detail["ticket"]
    return {
        "id": str(ticket["id"]),
        "number": ticket["number"],
        "title": ticket["title"],
        "status": ticket["status"],
        "roadmapStage": ticket["roadmapStage"],
        "version": ticket["version"],
        "targetVersion": ticket.get("targetVersion"),
        "updatedAt": ticket.get("updatedAt"),
    }


def command_list(client: TicketClient, args: argparse.Namespace) -> None:
    values: dict[str, Any] = {}
    for name in ("origin", "status", "keyword"):
        value = getattr(args, name)
        if value:
            values[name] = value
    if args.roadmap:
        values["roadmap"] = True
    result = client.list(values)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not isinstance(rows, list):
        fail("Ticket list response is missing rows")
    output(
        {
            "count": result.get("count", len(rows)),
            "page": result.get("page", 1),
            "pageSize": result.get("pageSize", len(rows)),
            "canMaintain": bool(result.get("canMaintain")),
            "rows": [ticket_summary(ticket) for ticket in rows],
        }
    )


def command_get(client: TicketClient, args: argparse.Namespace) -> None:
    output(sanitized_detail(client.resolve(args.reference)))


def command_append(client: TicketClient, args: argparse.Namespace) -> None:
    if not args.requirement_change_confirmed:
        fail(
            "Appending to the requirement body requires "
            "--requirement-change-confirmed after an explicit requirement change"
        )
    detail = client.resolve(args.reference)
    ticket = detail["ticket"]
    if args.heading in str(ticket.get("plainText") or ""):
        fail(f"Ticket already contains heading {args.heading!r}; refusing duplicate append")
    plan = {
        "action": "append",
        "ticket": readback_summary(detail),
        "heading": args.heading,
        "lines": args.line,
        "targetVersion": args.target_version,
        "requirementChangeConfirmed": True,
        "apply": args.apply,
    }
    if not args.apply:
        output(plan)
        return
    document, safe_html = append_document(ticket, args.heading, args.line)
    values: dict[str, Any] = {
        "ticketId": ticket["id"],
        "version": ticket["version"],
        "documentJson": document,
        "html": safe_html,
    }
    if args.target_version is not None:
        values["targetVersion"] = args.target_version
    client.action("updateTicket", values)
    output({"applied": True, "readback": readback_summary(client.detail(ticket["id"]))})


def command_comment(client: TicketClient, args: argparse.Namespace) -> None:
    detail = client.resolve(args.reference)
    ticket = detail["ticket"]
    document, safe_html = comment_document(args.heading, args.line)
    plan = {
        "action": "comment",
        "ticket": readback_summary(detail),
        "heading": args.heading,
        "lines": args.line,
        "runId": args.run_id,
        "apply": args.apply,
    }
    if not args.apply:
        output(plan)
        return
    values: dict[str, Any] = {
        "ticketId": ticket["id"],
        "documentJson": document,
        "html": safe_html,
    }
    if args.run_id is not None:
        values["runId"] = args.run_id
    result = client.action("addComment", values)
    comment = result.get("comment") if isinstance(result, dict) else None
    if not isinstance(comment, dict) or comment.get("id") is None:
        fail("Comment action returned no comment for readback")
    fresh = client.detail(ticket["id"])
    created = next(
        (
            item
            for item in fresh.get("comments", [])
            if str(item.get("id")) == str(comment["id"])
        ),
        None,
    )
    if created is None:
        fail("Comment was not present in immediate ticket readback")
    output(
        {
            "applied": True,
            "comment": activity_summary(created),
            "readback": readback_summary(fresh),
        }
    )


def transition_path(current: str, target: str) -> list[str]:
    if current == target:
        return []
    if target == "in_progress" and current in {
        "submitted",
        "planned",
        "awaiting_acceptance",
        "completed",
    }:
        return ["in_progress"]
    if target == "awaiting_acceptance":
        if current in {"submitted", "planned"}:
            return ["in_progress", "awaiting_acceptance"]
        if current == "in_progress":
            return ["awaiting_acceptance"]
    fail(f"Unsupported feedback-loop transition: {current} -> {target}")


def command_advance(client: TicketClient, args: argparse.Namespace) -> None:
    detail = client.resolve(args.reference)
    ticket = detail["ticket"]
    path = transition_path(ticket["status"], args.to)
    plan = {
        "action": "advance",
        "ticket": readback_summary(detail),
        "transitions": path,
        "note": args.note,
        "apply": args.apply,
    }
    if not args.apply:
        output(plan)
        return
    for status in path:
        result = client.action(
            "transitionTicket",
            {
                "ticketId": ticket["id"],
                "version": ticket["version"],
                "status": status,
                "note": args.note,
            },
        )
        ticket = result["ticket"]
    output({"applied": True, "readback": readback_summary(client.detail(ticket["id"]))})


def command_complete(client: TicketClient, args: argparse.Namespace) -> None:
    if not args.acceptance_confirmed:
        fail("Completion requires --acceptance-confirmed after explicit human acceptance")
    detail = client.resolve(args.reference)
    ticket = detail["ticket"]
    if ticket["status"] != "awaiting_acceptance":
        fail(f"Completion requires awaiting_acceptance, current status is {ticket['status']}")
    plan = {
        "action": "complete",
        "ticket": readback_summary(detail),
        "note": args.note,
        "acceptanceConfirmed": True,
        "apply": args.apply,
    }
    if not args.apply:
        output(plan)
        return
    result = client.action(
        "transitionTicket",
        {
            "ticketId": ticket["id"],
            "version": ticket["version"],
            "status": "completed",
            "note": args.note,
        },
    )
    output(
        {
            "applied": True,
            "readback": readback_summary(client.detail(result["ticket"]["id"])),
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List tickets")
    list_parser.add_argument("--origin", choices=TICKET_ORIGINS)
    list_parser.add_argument("--status", choices=TICKET_STATUSES)
    list_parser.add_argument("--keyword")
    list_parser.add_argument("--roadmap", action="store_true")
    list_parser.set_defaults(handler=command_list)

    get_parser = subparsers.add_parser(
        "get",
        help="Read one full ticket by id, number, or exact title",
    )
    get_parser.add_argument("reference")
    get_parser.set_defaults(handler=command_get)

    append_parser = subparsers.add_parser(
        "append",
        help="Append an explicitly confirmed amendment to the requirement body",
    )
    append_parser.add_argument("reference")
    append_parser.add_argument("--heading", required=True)
    append_parser.add_argument("--line", action="append", required=True)
    append_parser.add_argument("--target-version")
    append_parser.add_argument("--requirement-change-confirmed", action="store_true")
    append_parser.add_argument("--apply", action="store_true")
    append_parser.set_defaults(handler=command_append)

    comment_parser = subparsers.add_parser(
        "comment",
        help="Post a clarification, progress, release, or acceptance comment",
    )
    comment_parser.add_argument("reference")
    comment_parser.add_argument("--heading")
    comment_parser.add_argument("--line", action="append", required=True)
    comment_parser.add_argument("--run-id")
    comment_parser.add_argument("--apply", action="store_true")
    comment_parser.set_defaults(handler=command_comment)

    advance_parser = subparsers.add_parser(
        "advance",
        help="Advance to in_progress or awaiting_acceptance",
    )
    advance_parser.add_argument("reference")
    advance_parser.add_argument(
        "--to",
        choices=("in_progress", "awaiting_acceptance"),
        required=True,
    )
    advance_parser.add_argument("--note", required=True)
    advance_parser.add_argument("--apply", action="store_true")
    advance_parser.set_defaults(handler=command_advance)

    complete_parser = subparsers.add_parser(
        "complete",
        help="Complete only after explicit human acceptance",
    )
    complete_parser.add_argument("reference")
    complete_parser.add_argument("--note", required=True)
    complete_parser.add_argument("--acceptance-confirmed", action="store_true")
    complete_parser.add_argument("--apply", action="store_true")
    complete_parser.set_defaults(handler=command_complete)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    client = TicketClient(args.env_file)
    args.handler(client, args)


if __name__ == "__main__":
    main()
