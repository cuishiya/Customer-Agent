"""PDD websocket messages can carry numeric millisecond timestamps."""

from importlib import import_module
from types import SimpleNamespace

from Channel.pinduoduo.core.pdd_message_handler import MessageHandlerMixin
from Channel.pinduoduo.pdd_message import PDDChatMessage


def test_numeric_message_timestamp_is_accepted(monkeypatch):
    module = import_module("Channel.pinduoduo.core.pdd_message_handler")
    monkeypatch.setattr(module, "db_manager", SimpleNamespace(
        get_shop=lambda channel, shop_id: {"shop_name": "shop"},
    ))
    handler = MessageHandlerMixin()
    handler.channel_name = "pinduoduo"
    message = PDDChatMessage({
        "response": "push",
        "message": {
            "type": 0,
            "msg_id": 123,
            "ts": 1700000000000,
            "content": "hello",
            "from": {"role": "buyer", "uid": 1},
            "to": {"role": "cs", "uid": 2},
        },
    })

    context = handler._convert_to_context(message, "shop-id", "user-id", "username")

    assert context.kwargs.timestamp == "1700000000000"
    assert context.content == "hello"
