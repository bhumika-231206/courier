"""Read surfaces return cc/bcc so callers can tell empty from omitted (#92).

All addresses are invented example.com values. No live mailbox.
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import courier.server as server
from courier.jmap import Draft, JMAPClient
from courier.server import call_tool
from courier.state import StateStore
from tests.conftest import make_email

# Invented recipients used throughout this file.
TO_ALICE = "alice@example.com"
CC_CAROL = "carol@example.com"
CC_DAVE = "dave@example.com"
BCC_ERIN = "erin@example.com"
FROM_BOB = "bob@example.com"
ME = "me@example.com"


def _parse_client() -> JMAPClient:
    from courier.config import AccountConfig

    acct = AccountConfig(account_id="x", provider="fastmail", api_token="x")
    return JMAPClient(acct)


def _raw_email(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "id": "msg-1",
        "threadId": "thread-1",
        "mailboxIds": {"inbox-id": True},
        "from": [{"name": "Bob", "email": FROM_BOB}],
        "to": [{"email": ME}],
        "cc": [{"email": CC_CAROL}],
        "bcc": None,
        "subject": "Hello all",
        "receivedAt": "2026-04-13T18:42:22Z",
        "preview": "Hi",
        "textBody": [{"partId": "1"}],
        "bodyValues": {"1": {"value": "Hi everyone."}},
        "keywords": {},
        "hasAttachment": False,
        "inReplyTo": None,
        "references": [],
        "size": 100,
    }
    raw.update(overrides)
    return raw


def _addrs(items: Any) -> list[str]:
    if not items:
        return []
    out: list[str] = []
    for item in items:
        if isinstance(item, dict):
            out.append(item.get("email", ""))
        else:
            out.append(str(item))
    return out


class MemoryJMAP:
    """In-memory stand-in for JMAP write + read. Never hits the network."""

    def __init__(self) -> None:
        self.session = MagicMock(account_id="acct")
        self.store: dict[str, Any] = {}
        self._n = 0

    def _next_id(self) -> str:
        self._n += 1
        return f"mem-{self._n}"

    def seed(self, email) -> None:
        self.store[email.id] = email

    async def get_email(self, email_id: str):
        return self.store[email_id]

    async def get_thread(self, thread_id: str):
        return [e for e in self.store.values() if e.thread_id == thread_id]

    async def list_emails(self, mailbox_id=None, limit=50, **_kwargs):
        return list(self.store.values())[:limit]

    async def search_emails(self, **_kwargs):
        return list(self.store.values())

    async def list_sent(self, after: str, limit: int = 20):
        return list(self.store.values())[:limit]

    async def list_drafts(self, limit: int = 50):
        drafts = [
            Draft.from_email(e)
            for e in self.store.values()
            if "drafts" in e.mailbox_ids
        ]
        return drafts[:limit]

    async def get_mailbox_id(self, role: str) -> str:
        return f"{role}-id"

    async def create_draft(
        self, to, subject, body, cc=None, bcc=None, **_kwargs
    ) -> str:
        eid = self._next_id()
        self.store[eid] = make_email(
            id=eid,
            thread_id=f"thread-{eid}",
            mailbox_ids=["drafts"],
            from_address=ME,
            from_name="Me",
            to=_addrs(to),
            cc=_addrs(cc),
            bcc=_addrs(bcc),
            subject=subject,
            body_text=body,
            is_unread=False,
        )
        return eid

    async def reply_to(self, email_id, body, send=False, cc=None, **_kwargs):
        original = self.store[email_id]
        eid = self._next_id()
        stored = make_email(
            id=eid,
            thread_id=original.thread_id,
            mailbox_ids=["sent"] if send else ["drafts"],
            from_address=ME,
            from_name="Me",
            to=[original.from_address],
            cc=_addrs(cc),
            bcc=[],
            subject=f"Re: {original.subject}",
            body_text=body,
            is_unread=False,
        )
        self.store[eid] = stored
        return {
            "id": eid,
            "status": "sent" if send else "draft",
            "from": ME,
        }

    async def update_draft(self, draft_id: str, **kwargs) -> dict[str, str]:
        old = self.store.pop(draft_id)
        eid = self._next_id()
        self.store[eid] = make_email(
            id=eid,
            thread_id=old.thread_id,
            mailbox_ids=["drafts"],
            from_address=old.from_address,
            from_name=old.from_name,
            to=_addrs(kwargs["to"]) if "to" in kwargs else list(old.to),
            cc=_addrs(kwargs["cc"]) if "cc" in kwargs else list(old.cc),
            bcc=_addrs(kwargs["bcc"]) if "bcc" in kwargs else list(old.bcc),
            subject=kwargs.get("subject", old.subject),
            body_text=kwargs.get("body", old.body_text),
            is_unread=False,
        )
        return {"draft_id": eid}

    async def send_draft(self, draft_id: str) -> str:
        draft = self.store[draft_id]
        draft.mailbox_ids = ["sent"]
        return draft_id

    async def build_thread_digest(self, thread_id: str, max_tokens: int = 4000):
        client = _parse_client()
        client.get_thread = AsyncMock(  # type: ignore[method-assign]
            return_value=await self.get_thread(thread_id)
        )
        return await JMAPClient.build_thread_digest(
            client, thread_id, max_tokens=max_tokens
        )


async def _call(jmap, name: str, arguments: dict[str, Any] | None = None):
    async def fake_get_jmap():
        return jmap

    with patch.object(server, "_get_jmap", side_effect=fake_get_jmap):
        result = await call_tool(name, arguments or {})
    return json.loads(result[0].text)


# ── Parse / summary ────────────────────────────────────────────────────────


class TestParseAndSummary:
    def test_mail_properties_request_cc_and_bcc(self):
        assert "cc" in JMAPClient.MAIL_PROPERTIES
        assert "bcc" in JMAPClient.MAIL_PROPERTIES

    def test_inbound_with_cc(self):
        email = _parse_client()._parse_email(_raw_email())
        assert email.cc == [CC_CAROL]
        summary = email.summary()
        assert summary["cc"] == [CC_CAROL]
        assert summary["bcc"] == []
        assert "cc" in summary and "bcc" in summary

    def test_draft_with_cc_and_bcc(self):
        raw = _raw_email(
            id="draft-1",
            mailboxIds={"drafts": True},
            **{
                "from": [{"email": ME}],
                "to": [{"email": TO_ALICE}],
                "cc": [{"email": CC_CAROL}, {"email": CC_DAVE}],
                "bcc": [{"email": BCC_ERIN}],
            },
        )
        email = _parse_client()._parse_email(raw)
        draft = Draft.from_email(email)
        summary = draft.summary()
        assert summary["to"] == [TO_ALICE]
        assert summary["cc"] == [CC_CAROL, CC_DAVE]
        assert summary["bcc"] == [BCC_ERIN]

    def test_sent_reply_all(self):
        raw = _raw_email(
            id="sent-1",
            mailboxIds={"sent": True},
            **{
                "from": [{"email": ME}],
                "to": [{"email": TO_ALICE}],
                "cc": [{"email": CC_CAROL}, {"email": CC_DAVE}],
                "bcc": None,
            },
        )
        summary = _parse_client()._parse_email(raw).summary(max_body=10000)
        assert summary["to"] == [TO_ALICE]
        assert summary["cc"] == [CC_CAROL, CC_DAVE]
        assert summary["bcc"] == []

    def test_sent_with_cc_composed_outside_courier(self):
        """A Fastmail-web (or other client) sent message is just another
        JMAP Email object — parse + summary must surface its Cc line."""
        raw = _raw_email(
            id="ext-sent-1",
            mailboxIds={"sent": True},
            **{
                "from": [{"name": "Me", "email": ME}],
                "to": [{"email": TO_ALICE}],
                "cc": [{"email": CC_CAROL}],
                "bcc": [{"email": BCC_ERIN}],
                "subject": "Composed elsewhere",
            },
        )
        summary = _parse_client()._parse_email(raw).summary()
        assert summary["cc"] == [CC_CAROL]
        assert summary["bcc"] == [BCC_ERIN]

    def test_empty_cc_and_bcc_are_empty_lists(self):
        raw = _raw_email(cc=None, bcc=None)
        summary = _parse_client()._parse_email(raw).summary()
        assert summary["cc"] == []
        assert summary["bcc"] == []
        assert summary["cc"] is not None
        empty_lists = _raw_email(cc=[], bcc=[])
        summary2 = _parse_client()._parse_email(empty_lists).summary()
        assert summary2["cc"] == []
        assert summary2["bcc"] == []

    def test_missing_cc_or_bcc_is_not_reported_as_empty(self):
        client = _parse_client()
        missing_cc = _raw_email()
        del missing_cc["cc"]
        with pytest.raises(ValueError, match="missing 'cc'"):
            client._parse_email(missing_cc)

        missing_bcc = _raw_email()
        del missing_bcc["bcc"]
        with pytest.raises(ValueError, match="missing 'bcc'"):
            client._parse_email(missing_bcc)

    def test_summary_include_body_false_still_has_cc_bcc(self):
        summary = make_email(cc=[CC_CAROL], bcc=[]).summary(include_body=False)
        assert summary["cc"] == [CC_CAROL]
        assert summary["bcc"] == []
        assert "body" not in summary


# ── JMAP fetch requests bcc ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_email_requests_bcc_property():
    client = _parse_client()
    client.session = MagicMock(account_id="acct")
    captured: dict[str, Any] = {}

    async def fake_call(methods):
        captured["properties"] = methods[0][1]["properties"]
        return [["Email/get", {"list": [_raw_email(bcc=[{"email": BCC_ERIN}])]}, "0"]]

    client._call = fake_call  # type: ignore[method-assign]
    email = await client.get_email("msg-1")
    assert "bcc" in captured["properties"]
    assert "cc" in captured["properties"]
    assert email.bcc == [BCC_ERIN]


# ── MCP read / list surfaces ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_email_read_returns_cc_and_bcc():
    jmap = MemoryJMAP()
    jmap.seed(make_email(
        id="in-1",
        to=[ME],
        cc=[CC_CAROL],
        bcc=[],
        from_address=FROM_BOB,
    ))
    payload = await _call(jmap, "email_read", {"email_id": "in-1"})
    assert payload["to"] == [ME]
    assert payload["cc"] == [CC_CAROL]
    assert payload["bcc"] == []


@pytest.mark.asyncio
async def test_email_read_empty_cc_bcc_are_lists():
    jmap = MemoryJMAP()
    jmap.seed(make_email(id="in-2", cc=[], bcc=[]))
    payload = await _call(jmap, "email_read", {"email_id": "in-2"})
    assert payload["cc"] == []
    assert payload["bcc"] == []


@pytest.mark.asyncio
async def test_email_search_includes_cc():
    jmap = MemoryJMAP()
    jmap.seed(make_email(id="s-1", cc=[CC_CAROL, CC_DAVE]))
    payload = await _call(jmap, "email_search", {"query": "hello"})
    assert payload[0]["cc"] == [CC_CAROL, CC_DAVE]
    assert payload[0]["bcc"] == []


@pytest.mark.asyncio
async def test_email_inbox_includes_cc(tmp_path):
    jmap = MemoryJMAP()
    jmap.seed(make_email(id="i-1", cc=[CC_CAROL]))
    state = StateStore(tmp_path / "state.db")

    async def fake_get_jmap():
        return jmap

    with (
        patch.object(server, "_get_jmap", side_effect=fake_get_jmap),
        patch.object(server, "_get_state", return_value=state),
    ):
        payload = json.loads((await call_tool("email_inbox", {"limit": 10}))[0].text)

    found = [
        item
        for bucket, items in payload.items()
        if bucket != "_meta"
        for item in items
    ]
    assert found[0]["cc"] == [CC_CAROL]
    assert found[0]["bcc"] == []
    state.close()


@pytest.mark.asyncio
async def test_email_new_includes_cc(tmp_path):
    jmap = MemoryJMAP()
    jmap.seed(make_email(id="n-1", cc=[CC_DAVE], date="2026-11-02T14:20:00Z"))
    state = StateStore(tmp_path / "state.db")

    async def fake_get_jmap():
        return jmap

    with (
        patch.object(server, "_get_jmap", side_effect=fake_get_jmap),
        patch.object(server, "_get_state", return_value=state),
    ):
        payload = json.loads((await call_tool("email_new", {}))[0].text)

    found = [
        item
        for bucket, items in payload.items()
        if bucket not in {"new_emails", "consumer", "watermark_advanced"}
        for item in items
    ]
    assert found[0]["cc"] == [CC_DAVE]
    state.close()


@pytest.mark.asyncio
async def test_email_drafts_include_cc_and_bcc():
    jmap = MemoryJMAP()
    jmap.seed(make_email(
        id="d-1",
        mailbox_ids=["drafts"],
        to=[TO_ALICE],
        cc=[CC_CAROL],
        bcc=[BCC_ERIN],
    ))
    payload = await _call(jmap, "email_drafts", {})
    assert payload[0]["cc"] == [CC_CAROL]
    assert payload[0]["bcc"] == [BCC_ERIN]


@pytest.mark.asyncio
async def test_email_sent_since_includes_cc_and_bcc():
    jmap = MemoryJMAP()
    jmap.seed(make_email(
        id="sent-ext",
        mailbox_ids=["sent"],
        to=[TO_ALICE],
        cc=[CC_CAROL],
        bcc=[BCC_ERIN],
        from_address=ME,
    ))
    payload = await _call(
        jmap, "email_sent_since", {"after": "2026-01-01T00:00:00Z"}
    )
    assert payload[0]["cc"] == [CC_CAROL]
    assert payload[0]["bcc"] == [BCC_ERIN]


@pytest.mark.asyncio
async def test_email_thread_includes_cc():
    jmap = MemoryJMAP()
    jmap.seed(make_email(id="t-1", thread_id="th-1", cc=[CC_CAROL]))
    payload = await _call(jmap, "email_thread", {"thread_id": "th-1"})
    assert payload[0]["cc"] == [CC_CAROL]
    assert payload[0]["bcc"] == []


@pytest.mark.asyncio
async def test_email_thread_digest_includes_cc():
    jmap = MemoryJMAP()
    jmap.seed(make_email(
        id="t-2", thread_id="th-2", to=[ME], cc=[CC_CAROL], bcc=[],
    ))
    payload = await _call(jmap, "email_thread_digest", {"thread_id": "th-2"})
    msg = payload["messages"][0]
    assert msg["to"] == [ME]
    assert msg["cc"] == [CC_CAROL]
    assert msg["bcc"] == []


# ── Round trip through write tools ─────────────────────────────────────────


@pytest.mark.asyncio
async def test_email_draft_cc_round_trips_through_email_read():
    jmap = MemoryJMAP()
    created = await _call(jmap, "email_draft", {
        "to": [{"email": TO_ALICE}],
        "subject": "Draft with cc",
        "body": "Hello",
        "cc": [{"email": CC_CAROL}, {"email": CC_DAVE}],
    })
    payload = await _call(jmap, "email_read", {"email_id": created["draft_id"]})
    assert payload["to"] == [TO_ALICE]
    assert payload["cc"] == [CC_CAROL, CC_DAVE]
    assert payload["bcc"] == []


@pytest.mark.asyncio
async def test_email_reply_cc_round_trips_through_email_read():
    jmap = MemoryJMAP()
    jmap.seed(make_email(
        id="orig-1",
        thread_id="th-reply",
        from_address=TO_ALICE,
        to=[ME],
        cc=[CC_CAROL, CC_DAVE],
        subject="Hello all",
    ))
    replied = await _call(jmap, "email_reply", {
        "email_id": "orig-1",
        "body": "Thanks all",
        "cc": [{"email": CC_CAROL}, {"email": CC_DAVE}],
        "send": False,
    })
    payload = await _call(jmap, "email_read", {"email_id": replied["id"]})
    assert payload["to"] == [TO_ALICE]
    assert payload["cc"] == [CC_CAROL, CC_DAVE]


@pytest.mark.asyncio
async def test_draft_update_cc_round_trips_through_email_read():
    jmap = MemoryJMAP()
    created = await _call(jmap, "email_draft", {
        "to": [{"email": TO_ALICE}],
        "subject": "Draft",
        "body": "Hello",
        "cc": [{"email": CC_CAROL}],
    })
    updated = await _call(jmap, "draft_update", {
        "draft_id": created["draft_id"],
        "cc": [{"email": CC_CAROL}, {"email": CC_DAVE}],
    })
    payload = await _call(jmap, "email_read", {"email_id": updated["draft_id"]})
    assert payload["cc"] == [CC_CAROL, CC_DAVE]


@pytest.mark.asyncio
async def test_draft_send_then_email_read_shows_cc():
    jmap = MemoryJMAP()
    created = await _call(jmap, "email_draft", {
        "to": [{"email": TO_ALICE}],
        "subject": "Reply all",
        "body": "Thanks",
        "cc": [{"email": CC_CAROL}, {"email": CC_DAVE}],
    })
    sent = await _call(jmap, "draft_send", {"draft_id": created["draft_id"]})
    assert sent["sent"] is True
    payload = await _call(jmap, "email_read", {"email_id": sent["email_id"]})
    assert payload["to"] == [TO_ALICE]
    assert payload["cc"] == [CC_CAROL, CC_DAVE]
    assert payload["bcc"] == []


@pytest.mark.asyncio
async def test_email_read_of_externally_composed_sent_mail():
    """Sent mail created outside Courier still surfaces Cc/Bcc on read."""
    jmap = MemoryJMAP()
    jmap.seed(make_email(
        id="web-sent-1",
        mailbox_ids=["sent"],
        from_address=ME,
        to=[TO_ALICE],
        cc=[CC_CAROL],
        bcc=[BCC_ERIN],
        subject="Composed elsewhere",
    ))
    payload = await _call(jmap, "email_read", {"email_id": "web-sent-1"})
    assert payload["cc"] == [CC_CAROL]
    assert payload["bcc"] == [BCC_ERIN]
