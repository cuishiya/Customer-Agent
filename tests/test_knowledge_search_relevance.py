"""Customer-service search must handle natural questions and expanded queries."""

from importlib import import_module
from datetime import datetime, timedelta

from database.db_manager import DatabaseManager
from database.models import CustomerServiceKnowledge, ProductKnowledge


def test_warehouse_answer_survives_query_expansion_and_newer_matches(tmp_path, monkeypatch):
    manager = DatabaseManager(str(tmp_path / "knowledge.db"))
    try:
        assert manager.add_shop("pinduoduo", "211662437", "店铺", None)
        assert manager.add_shop("pinduoduo", "other", "其他店铺", None)
        shop_pk = manager.get_shop("pinduoduo", "211662437")["id"]
        other_pk = manager.get_shop("pinduoduo", "other")["id"]
        with manager.session_scope() as session:
            session.add(CustomerServiceKnowledge(
                shop_id=shop_pk, title="福建仓发货", content="店铺商品由福建仓发货。",
            ))
            session.add(CustomerServiceKnowledge(
                shop_id=shop_pk, title="退货退款仓库验收",
                content="退货包裹需退回仓库签收验收后办理退款。",
                created_at=datetime.now() + timedelta(minutes=1),
            ))
            for index in range(15):
                session.add(CustomerServiceKnowledge(
                    shop_id=shop_pk, title=f"发货后问题{index}", content="发货后请看物流。",
                ))
            session.add(CustomerServiceKnowledge(
                shop_id=shop_pk, title="发货仓地址", content="过时信息", enabled=False,
            ))
            session.add(CustomerServiceKnowledge(
                shop_id=other_pk, title="发货仓地址", content="其他店铺的地址",
            ))
            session.add(ProductKnowledge(
                shop_id=shop_pk, goods_id=1, goods_name="商品", extracted_content="发货信息待查",
            ))

        module = import_module("database.knowledge_service")
        monkeypatch.setattr(module, "db_manager", manager)
        service = module.KnowledgeService()

        for query in ("发货仓 发货地 仓库地址", "发货仓在哪里"):
            result = service.search_knowledge(shop_id=211662437, query=query)
            titles = [item.title for item in result["customer_service_knowledge"]]
            assert titles[0] == "福建仓发货"
            assert "发货仓地址" not in titles
    finally:
        manager.dispose()
