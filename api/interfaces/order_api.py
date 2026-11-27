"""订单模块接口（OmsOrderController，参数结构以 Controller/DTO 源码为准）"""
from __future__ import annotations

from api.api_client import MallAdminClient


class OrderApi:
    def __init__(self, client: MallAdminClient):
        self.c = client

    def list(self, *, page_num: int = 1, page_size: int = 10, **filters):
        """filters: orderSn / receiverKeyword / status / orderType / sourceType / createTime"""
        params = {"pageNum": page_num, "pageSize": page_size, **filters}
        return self.c.get("/order/list", params=params)

    def detail(self, order_id: int):
        return self.c.get(f"/order/{order_id}")

    def delivery(self, items: list[dict]):
        """批量发货。items: [{"orderId": int, "deliveryCompany": str, "deliverySn": str}]"""
        return self.c.post("/order/update/delivery", json=items)

    def close(self, ids: list[int], note: str):
        return self.c.post("/order/update/close", params=[("ids", i) for i in ids] + [("note", note)])

    def delete(self, ids: list[int]):
        return self.c.post("/order/delete", params=[("ids", i) for i in ids])

    def update_note(self, order_id: int, note: str, status: int = 0):
        return self.c.post("/order/update/note", params={"id": order_id, "note": note, "status": status})

    def update_receiver_info(self, **fields):
        """fields: orderId / receiverName / receiverPhone / receiverPostCode / receiverDetailAddress / ..."""
        return self.c.post("/order/update/receiverInfo", json=fields)

    def update_money_info(self, order_id: int, freight_amount: float = 0, discount_amount: float = 0):
        payload = {"orderId": order_id, "freightAmount": freight_amount, "discountAmount": discount_amount}
        return self.c.post("/order/update/moneyInfo", json=payload)
