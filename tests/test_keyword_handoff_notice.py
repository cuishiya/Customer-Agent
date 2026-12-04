"""A successful manual handoff should be visible to the buyer."""

import asyncio
from importlib import import_module
from types import SimpleNamespace

from bridge.context import ChannelType
from Message.handlers.keyword_handler import KeywordDetectionHandler


class FakeSender:
    def __init__(self, transfer_success=True, notice_success=True):
        self.calls = []
        self.transfer_success = transfer_success
        self.notice_success = notice_success

    def get_cs_list(self, shop_id, user_id):
        self.calls.append(("list", shop_id, user_id))
        return {
            "cs_shop_user": {"username": "当前客服"},
            "cs_other": {"username": "人工客服"},
        }

    def transfer_to_cs(self, shop_id, user_id, buyer_uid, cs_uid):
        self.calls.append(("transfer", shop_id, user_id, buyer_uid, cs_uid))
        return {"success": self.transfer_success}

    def send_text(self, shop_id, user_id, buyer_uid, text):
        self.calls.append(("notice", shop_id, user_id, buyer_uid, text))
        return {"success": self.notice_success}


def _handle(monkeypatch, sender):
    module = import_module("Message.handlers.keyword_handler")
    monkeypatch.setattr(module, "get_sender", lambda channel_type: sender)
    monkeypatch.setattr(KeywordDetectionHandler, "_load_keywords", lambda self: {"人工"})
    handler = KeywordDetectionHandler()
    context = SimpleNamespace(
        kwargs={"shop_id": "shop", "user_id": "user", "from_uid": "buyer"},
        channel_type=ChannelType.PINDUODUO,
    )
    return asyncio.run(handler.handle(context, {}))


def test_successful_handoff_sends_buyer_notice_after_transfer(monkeypatch):
    sender = FakeSender()

    assert _handle(monkeypatch, sender) is True
    assert sender.calls == [
        ("list", "shop", "user"),
        ("transfer", "shop", "user", "buyer", "cs_other"),
        ("notice", "shop", "user", "buyer", "已为您转接人工客服，请稍等～"),
    ]


def test_failed_notice_does_not_send_transferred_chat_to_ai(monkeypatch):
    sender = FakeSender(notice_success=False)

    assert _handle(monkeypatch, sender) is True
    assert [call[0] for call in sender.calls] == ["list", "transfer", "notice"]


def test_failed_handoff_does_not_claim_transfer_succeeded(monkeypatch):
    sender = FakeSender(transfer_success=False)

    assert _handle(monkeypatch, sender) is False
    assert [call[0] for call in sender.calls] == ["list", "transfer"]
