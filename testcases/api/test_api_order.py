"""订单模块接口用例（API-ORDER-001~016），写接口消耗种子订单由 conftest fixture 保障"""
import json
import time

import allure

from api.api_client import MallAdminClient, assert_common
from utils.db import db_query


def _first_order(status: int, cols: str = "id, order_sn") -> tuple:
    row = db_query(
        f"SELECT {cols} FROM mall.oms_order WHERE status = %s AND delete_status = 0 ORDER BY id LIMIT 1", (status,)
    )
    assert row, f"前置：应存在 status={status} 的未删订单（fixture 保障）"
    return row[0]


def _db_order(order_id: int, cols: str = "*") -> tuple:
    return db_query(f"SELECT {cols} FROM mall.oms_order WHERE id = %s", (order_id,))[0]


@allure.epic("mall-admin 接口自动化")
@allure.feature("订单管理")
class TestOrderQuery:

    @allure.title("API-ORDER-001 订单无条件分页查询")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_order_list_paging(self, order_api):
        body = assert_common(order_api.list(page_num=1, page_size=10))
        data = body["data"]
        db_total = db_query("SELECT COUNT(*) FROM mall.oms_order WHERE delete_status = 0")[0][0]
        assert data["total"] == db_total, f"total={data['total']} 应与 DB={db_total} 一致"
        assert len(data["list"]) <= 10

    @allure.title("API-ORDER-002 未授权查询订单列表")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_order_list_unauthorized(self):
        c = MallAdminClient()
        resp = c.get("/order/list", auth=False, params={"pageNum": 1, "pageSize": 5})
        assert_common(resp, code=401)

    @allure.title("API-ORDER-003 status筛选与DB数量对齐")
    def test_order_filter_status_align_db(self, order_api):
        for status in (0, 1, 4):
            body = assert_common(order_api.list(status=status))
            db_total = db_query(
                "SELECT COUNT(*) FROM mall.oms_order WHERE status = %s AND delete_status = 0", (status,)
            )[0][0]
            assert body["data"]["total"] == db_total, f"status={status}: 接口 total 应与 DB 一致"
            for item in body["data"]["list"]:
                assert item["status"] == status

    @allure.title("API-ORDER-004 orderSn精确查询")
    def test_order_by_sn(self, order_api):
        _, sn = _first_order(1)
        body = assert_common(order_api.list(orderSn=sn))
        assert body["data"]["total"] == 1, "订单号应唯一命中"
        item = body["data"]["list"][0]
        assert item["orderSn"] == sn

    @allure.title("API-ORDER-005 orderSn+status组合查询")
    def test_order_combined(self, order_api):
        oid, sn = _first_order(1)
        real_status = _db_order(oid, "status")[0]
        # 匹配组合：命中
        body = assert_common(order_api.list(orderSn=sn, status=real_status))
        assert body["data"]["total"] >= 1
        # 不匹配组合：空结果（status=1 与待付款 status=0 不可能同时成立）
        if real_status != 0:
            body = assert_common(order_api.list(orderSn=sn, status=0))
            assert body["data"]["total"] == 0
        else:
            body = assert_common(order_api.list(orderSn=sn, status=1))
            assert body["data"]["total"] == 0

    @allure.title("API-ORDER-006 分页越界边界")
    def test_order_paging_edges(self, order_api):
        body = assert_common(order_api.list(page_num=9999, page_size=10))
        assert body["data"]["list"] == []
        resp = order_api.list(page_num=1, page_size=0)
        assert resp.status_code == 200

    @allure.title("API-ORDER-007 订单详情含商品明细")
    def test_order_detail(self, order_api):
        oid, sn = _first_order(1)
        detail = assert_common(order_api.detail(oid))["data"]
        assert detail["id"] == oid and detail["orderSn"] == sn
        db_items = db_query("SELECT COUNT(*) FROM mall.oms_order_item WHERE order_id = %s", (oid,))[0][0]
        assert len(detail["orderItemList"]) == db_items, "明细数量应与 oms_order_item 一致"

    @allure.title("API-ORDER-008 详情不存在订单id")
    def test_order_detail_not_exist(self, order_api):
        resp = order_api.detail(99999999)
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"] is None or body["code"] != 200


@allure.epic("mall-admin 接口自动化")
@allure.feature("订单管理")
class TestOrderWrite:

    @allure.title("API-ORDER-009 备注订单并还原")
    def test_update_note_restore(self, order_api):
        oid, _ = _first_order(1, "id, order_sn")
        orig = _db_order(oid, "note")[0]
        try:
            body = assert_common(order_api.update_note(oid, "API备注测试"))
            assert body["data"] == 1
            assert _db_order(oid, "note")[0] == "API备注测试"
        finally:
            order_api.update_note(oid, orig or "")
            assert _db_order(oid, "note")[0] == (orig or ""), "还原：note 应恢复原值"

    @allure.title("API-ORDER-010 修改收货人信息并还原")
    def test_update_receiver_restore(self, order_api):
        oid, _ = _first_order(1, "id, order_sn")
        orig = _db_order(oid, "receiver_name, receiver_phone, receiver_detail_address")
        try:
            body = assert_common(order_api.update_receiver_info(
                orderId=oid, receiverName="接口收货人", receiverPhone="13800000000",
                receiverDetailAddress="接口测试地址"))
            assert body["data"] == 1
            row = _db_order(oid, "receiver_name, receiver_phone, receiver_detail_address")
            assert row == ("接口收货人", "13800000000", "接口测试地址")
        finally:
            order_api.update_receiver_info(
                orderId=oid, receiverName=orig[0], receiverPhone=orig[1], receiverDetailAddress=orig[2])
            assert _db_order(oid, "receiver_name, receiver_phone, receiver_detail_address") == orig, \
                "还原：收货人信息应恢复原值"

    @allure.title("API-ORDER-011 批量关闭待付款订单")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_close_pending(self, order_api):
        oid, sn = _first_order(0)
        note = f"API关闭测试_{time.strftime('%H%M%S')}"
        before = db_query(
            "SELECT COUNT(*) FROM mall.oms_order_operate_history WHERE order_id = %s", (oid,)
        )[0][0]
        body = assert_common(order_api.close([oid], note))
        assert body["data"] == 1
        assert _db_order(oid, "status")[0] == 4, "待付款订单关闭后 status 应为 4"
        # 关闭备注落库于订单操作历史表（源码 OmsOrderServiceImpl.close L73）
        after = db_query(
            "SELECT COUNT(*) FROM mall.oms_order_operate_history WHERE order_id = %s", (oid,)
        )[0][0]
        assert after == before + 1, f"应新增一条操作历史（before={before}, after={after}）"
        row = db_query(
            "SELECT order_status, note FROM mall.oms_order_operate_history WHERE order_id = %s "
            "ORDER BY id DESC LIMIT 1", (oid,)
        )[0]
        assert row[0] == 4 and row[1] == f"订单关闭:{note}", f"历史 note 应为「订单关闭:{note}」，实际 {row[1]!r}"
        allure.attach(json.dumps({"orderId": oid, "orderSn": sn, "status→": 4,
                                  "historyNote": row[1]}, ensure_ascii=False),
                      name="落库证据", attachment_type=allure.attachment_type.JSON)

    @allure.title("API-ORDER-012 批量发货传真实物流单号（后端落库校验·缺陷根因定位）")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_delivery_real_sn_db_check(self, order_api):
        oid, sn = _first_order(1)
        delivery_sn = f"SF-API-{time.strftime('%H%M%S')}"
        body = assert_common(order_api.delivery(
            [{"orderId": oid, "deliveryCompany": "顺丰", "deliverySn": delivery_sn}]))
        assert body["data"] == 1
        row = _db_order(oid, "status, delivery_sn")
        assert row[0] == 2, f"待发货订单发货后 status 应为 2，实际 {row[0]}"
        # 后端接口层校验：delivery_sn 应等于传入单号
        assert row[1] == delivery_sn, \
            f"delivery_sn 应为传入「{delivery_sn}」，实际落库「{row[1]}」"
        allure.attach(json.dumps({
            "orderId": oid, "orderSn": sn, "传入deliverySn": delivery_sn, "落库deliverySn": row[1],
            "结论": "后端接口接收并正确落库传入单号；BUG-2025-001 根因闭环定位为前端传参硬编码"
                    "（deliverOrderList.vue L50 deliverySn: item.orderSn），后端无缺陷",
        }, ensure_ascii=False), name="根因定位证据", attachment_type=allure.attachment_type.JSON)

    @allure.title("API-ORDER-013 发货传空deliverySn行为验证")
    def test_delivery_empty_sn(self, order_api):
        oid, sn = _first_order(1)
        resp = order_api.delivery([{"orderId": oid, "deliveryCompany": "顺丰", "deliverySn": ""}])
        row = _db_order(oid, "status, delivery_sn")
        allure.attach(json.dumps({
            "orderId": oid, "orderSn": sn, "businessCode": resp.json().get("code"),
            "db_status": row[0], "db_delivery_sn": row[1], "行为": "空单号发货成功且落库空串，可发货无校验（BUG-2025-001 佐证）",
        }, ensure_ascii=False), name="空单号发货证据", attachment_type=allure.attachment_type.JSON)
        assert resp.json()["code"] == 200, "空单号发货应成功（UI 层已证实，接口层交叉验证）"

    @allure.title("API-ORDER-014 关闭不存在订单id")
    def test_close_not_exist(self, order_api):
        resp = order_api.close([99999999], "API关闭测试")
        assert resp.status_code == 200
        assert resp.json()["code"] == 500

    @allure.title("API-ORDER-015 删除订单落库校验")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_delete_order_db_check(self, order_api):
        # 选取已发货/已完成订单（富余池），不消耗 0/1/4 状态保障存量
        row = db_query(
            "SELECT id, order_sn FROM mall.oms_order WHERE status IN (2, 3) AND delete_status = 0 ORDER BY id LIMIT 1"
        )
        assert row, "前置：应存在可删除的已发货/已完成订单"
        oid, sn = row[0]
        body = assert_common(order_api.delete([oid]))
        assert body["data"] == 1
        delete_status = _db_order(oid, "delete_status")[0]
        assert delete_status == 1, f"删除后 delete_status 应为 1（逻辑删除），实际 {delete_status}"
        allure.attach(json.dumps({"orderId": oid, "orderSn": sn, "delete_status→": 1}, ensure_ascii=False),
                      name="删除落库证据", attachment_type=allure.attachment_type.JSON)

    @allure.title("API-ORDER-016 ids传非法非数字")
    def test_delete_invalid_ids(self, order_api):
        resp = order_api.delete(["abc"])
        body = resp.json()
        # 服务不崩溃：类型转换失败返回 HTTP 400 或统一响应错误码
        assert resp.status_code == 400 or body.get("code") != 200, \
            f"非法 ids 应返回错误（HTTP {resp.status_code}, code {body.get('code')}）"
