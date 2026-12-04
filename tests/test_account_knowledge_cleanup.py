"""Deleting the final account must remove its shop-scoped knowledge."""

import sqlite3

from sqlalchemy import select

from database.db_manager import DatabaseManager
from database.models import Account, CustomerServiceKnowledge, ProductKnowledge, Shop


def test_deleting_last_account_cleans_only_its_shops_knowledge(tmp_path):
    manager = DatabaseManager(str(tmp_path / "shops.db"))
    try:
        for shop_id in ("shared", "other"):
            assert manager.add_shop("pinduoduo", shop_id, shop_id, None)
        for user_id, shop_id in (("first", "shared"), ("second", "shared"), ("other", "other")):
            assert manager.add_account("pinduoduo", shop_id, user_id, user_id, "password")

        shared_id = manager.get_shop("pinduoduo", "shared")["id"]
        other_id = manager.get_shop("pinduoduo", "other")["id"]
        with manager.session_scope() as session:
            for shop_pk in (shared_id, other_id):
                session.add(ProductKnowledge(shop_id=shop_pk, goods_id=1, goods_name="item"))
                session.add(CustomerServiceKnowledge(shop_id=shop_pk, title="question", content="answer"))

        assert manager.delete_account("pinduoduo", "shared", "first")
        assert manager.get_shop("pinduoduo", "shared") is not None
        with manager.session_scope() as session:
            assert session.scalar(select(ProductKnowledge).where(ProductKnowledge.shop_id == shared_id))

        assert manager.delete_account("pinduoduo", "shared", "second")
        assert manager.get_shop("pinduoduo", "shared") is None
        with manager.session_scope() as session:
            assert session.scalar(select(ProductKnowledge).where(ProductKnowledge.shop_id == shared_id)) is None
            assert session.scalar(select(CustomerServiceKnowledge).where(CustomerServiceKnowledge.shop_id == shared_id)) is None
            assert session.scalar(select(Shop).where(Shop.id == other_id))
            assert session.scalar(select(Account).where(Account.shop_id == other_id))
            assert session.scalar(select(ProductKnowledge).where(ProductKnowledge.shop_id == other_id))
            assert session.scalar(select(CustomerServiceKnowledge).where(CustomerServiceKnowledge.shop_id == other_id))
    finally:
        manager.dispose()


def test_startup_cleans_legacy_orphaned_auto_added_shop(tmp_path):
    db_path = str(tmp_path / "legacy.db")
    manager = DatabaseManager(db_path)
    try:
        assert manager.add_shop("pinduoduo", "orphan", "orphan", None, "由登录自动添加")
        assert manager.add_shop("pinduoduo", "manual", "manual", None)
        orphan_id = manager.get_shop("pinduoduo", "orphan")["id"]
        with manager.session_scope() as session:
            session.add(ProductKnowledge(shop_id=orphan_id, goods_id=1, goods_name="item"))
            session.add(CustomerServiceKnowledge(shop_id=orphan_id, title="question", content="answer"))
    finally:
        manager.dispose()

    manager = DatabaseManager(db_path)
    try:
        assert manager.get_shop("pinduoduo", "orphan") is None
        assert manager.get_shop("pinduoduo", "manual") is not None
        with manager.session_scope() as session:
            assert session.scalar(select(ProductKnowledge).where(ProductKnowledge.shop_id == orphan_id)) is None
            assert session.scalar(select(CustomerServiceKnowledge).where(CustomerServiceKnowledge.shop_id == orphan_id)) is None
    finally:
        manager.dispose()


def test_delete_shop_cascades_knowledge(tmp_path):
    manager = DatabaseManager(str(tmp_path / "direct.db"))
    try:
        assert manager.add_shop("pinduoduo", "shop", "shop", None)
        shop_pk = manager.get_shop("pinduoduo", "shop")["id"]
        with manager.session_scope() as session:
            session.add(ProductKnowledge(shop_id=shop_pk, goods_id=1, goods_name="item"))
            session.add(CustomerServiceKnowledge(shop_id=shop_pk, title="question", content="answer"))

        assert manager.delete_shop("pinduoduo", "shop")
        with manager.session_scope() as session:
            assert session.scalar(select(ProductKnowledge).where(ProductKnowledge.shop_id == shop_pk)) is None
            assert session.scalar(select(CustomerServiceKnowledge).where(CustomerServiceKnowledge.shop_id == shop_pk)) is None
    finally:
        manager.dispose()


def test_deleting_last_account_updates_main_db_file(tmp_path):
    db_path = tmp_path / "checkpoint.db"
    manager = DatabaseManager(str(db_path))
    try:
        assert manager.add_shop("pinduoduo", "old", "old", None)
        assert manager.add_account("pinduoduo", "old", "only", "only", "password")
        with sqlite3.connect(db_path) as connection:
            assert connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0

        assert manager.delete_account("pinduoduo", "old", "only")
        with sqlite3.connect(db_path.as_uri() + "?immutable=1", uri=True) as main_file:
            assert main_file.execute("SELECT COUNT(*) FROM shops").fetchone()[0] == 0
    finally:
        manager.dispose()
