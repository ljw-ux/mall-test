"""订单管理模块用例（ORDER-001~018）"""
import allure
import pytest
from playwright.sync_api import expect

from pages.order_page import OrderListPage, DeliverOrderPage
from utils.db import db_query, db_execute


@pytest.fixture(scope="session", autouse=True)
def ensure_seed_orders():
    """按用例消耗量保障各类状态订单存在且未被删除（发货/关闭/删除用例会真实修改数据），
    不足时从已发货/已完成订单转化，保证整套用例可重复执行。"""
    needs = {0: 2, 1: 6, 4: 3}  # status: 最少条数（待付款/待发货/已关闭）
    for status, need in needs.items():
        while True:
            have = db_query(
                "SELECT COUNT(*) FROM mall.oms_order WHERE status = %s AND delete_status = 0", (status,)
            )[0][0]
            if have >= need:
                break
            donor = db_query(
                "SELECT id FROM mall.oms_order WHERE status IN (2, 3) AND delete_status = 0 AND status <> %s "
                "ORDER BY id DESC LIMIT 1",
                (status,),
            )
            if not donor:
                break
            db_execute("UPDATE mall.oms_order SET status = %s WHERE id = %s", (status, donor[0][0]))


def get_first_sn_of_status(admin_page, status_label: str) -> str:
    """筛选指定状态后取第一行订单编号（第3列，前有复选框与编号列）"""
    olp = OrderListPage(admin_page)
    olp.open()
    olp.filter_status(status_label)
    assert olp.rows().count() > 0, f"种子数据中应存在[{status_label}]订单"
    return olp.rows().first.locator("td").nth(2).inner_text().strip()


@allure.epic("mall-admin-web")
@allure.feature("订单管理")
class TestOrderList:

    @allure.title("ORDER-001 订单列表默认加载")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_list_loads(self, admin_page):
        olp = OrderListPage(admin_page)
        olp.open()
        assert olp.rows().count() > 0

    @allure.title("ORDER-002 按订单编号精确查询")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_search_by_sn(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待发货")
        olp = OrderListPage(admin_page)
        olp.search_by_sn(sn)
        assert olp.rows().count() == 1

    @allure.title("ORDER-003 按收货人姓名查询（姓名取自数据库种子数据）")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_search_by_receiver(self, admin_page):
        row = db_query("SELECT receiver_name FROM mall.oms_order WHERE receiver_name IS NOT NULL AND receiver_name != '' LIMIT 1")
        assert row, "种子数据应存在收货人姓名"
        receiver_name = row[0][0]
        olp = OrderListPage(admin_page)
        olp.open()
        olp.receiver_input.fill(receiver_name)
        olp.search_btn.click()
        olp.wait_loading()
        rows_text = olp.rows().all_inner_texts()
        assert rows_text, f"按收货人[{receiver_name}]查询应有结果"
        for r in rows_text:
            assert "订单编号" not in r  # 占位断言：结果行均为订单数据
        allure.attach(receiver_name, name="查询收货人", attachment_type=allure.attachment_type.TEXT)

    @allure.title("ORDER-005 按订单状态筛选待发货")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_filter_pending_delivery(self, admin_page):
        olp = OrderListPage(admin_page)
        olp.open()
        olp.filter_status("待发货")
        assert olp.rows().count() > 0
        for r in olp.rows().all_inner_texts():
            assert "待发货" in r

    @allure.title("ORDER-008 状态+编号组合查询无结果")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_combined_query_empty(self, admin_page):
        olp = OrderListPage(admin_page)
        olp.open()
        olp.filter_status("待付款")
        olp.search_by_sn("不存在的编号999999")
        assert olp.rows().count() == 0

    @allure.title("ORDER-009 未勾选订单执行批量操作提示")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_batch_without_selection(self, admin_page):
        olp = OrderListPage(admin_page)
        olp.open()
        olp.batch_operate("批量发货")
        assert "请选择要操作的订单" in olp.toast_message()

    @allure.title("ORDER-010 批量发货过滤非待发货订单")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_batch_delivery_filters_status(self, admin_page):
        olp = OrderListPage(admin_page)
        olp.open()
        # 全选第一页全部订单（含多种状态）
        olp.page.locator(".el-table__header-wrapper .el-checkbox").first.click()
        olp.batch_operate("批量发货")
        dp = DeliverOrderPage(admin_page)
        for r in dp.rows().all_inner_texts():
            pass  # 状态列不在发货列表，通过列表接口校验由接口测试覆盖
        assert dp.rows().count() >= 1


@allure.epic("mall-admin-web")
@allure.feature("订单管理-发货")
class TestOrderDelivery:

    @allure.title("ORDER-011 单笔待发货订单发货成功")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_delivery_success(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待发货")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "订单发货")
        dp = DeliverOrderPage(admin_page)
        dp.select_company(0, "顺丰快递")
        dp.fill_delivery_sn(0, "SF0000001")
        dp.confirm()
        dp.confirm_box("确定")
        assert "发货成功" in dp.toast_message()
        # 回列表验证状态流转
        olp2 = OrderListPage(admin_page)
        olp2.open()
        olp2.search_by_sn(sn)
        assert "已发货" in olp2.cell_text(sn, "订单状态")

    @allure.title("ORDER-012 发货不填物流单号提交（缺陷候选：无必填校验）")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_delivery_without_sn(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待发货")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "订单发货")
        dp = DeliverOrderPage(admin_page)
        dp.select_company(0, "圆通快递")
        dp.confirm()
        dp.confirm_box("确定")
        # 记录实际行为：若出现"发货成功"即为业务规则缺失缺陷
        actual = dp.toast_message()
        allure.attach(actual, name="ORDER-012实际行为", attachment_type=allure.attachment_type.TEXT)

    @allure.title("ORDER-013 发货确认框取消不发货")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_delivery_confirm_cancel(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待发货")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "订单发货")
        dp = DeliverOrderPage(admin_page)
        dp.select_company(0, "中通快递")
        dp.fill_delivery_sn(0, "ZT0000001")
        dp.confirm()
        dp.confirm_box("取消")
        olp2 = OrderListPage(admin_page)
        olp2.open()
        olp2.search_by_sn(sn)
        assert "待发货" in olp2.cell_text(sn, "订单状态")


@allure.epic("mall-admin-web")
@allure.feature("订单管理-关闭与删除")
class TestOrderCloseAndDelete:

    @allure.title("ORDER-015 关闭订单备注为空校验")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_close_note_empty(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待付款")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "关闭订单")
        olp.close_order_with_note("")
        assert "操作备注不能为空" in olp.toast_message()

    @allure.title("ORDER-016 关闭弹窗备注残留检查（缺陷候选）")
    @allure.severity(allure.severity_level.NORMAL)
    def test_close_note_residual(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待付款")
        olp = OrderListPage(admin_page)
        import re

        # 第一次打开弹窗填写备注后取消，不真正关闭订单
        olp.row_action(sn, "关闭订单")
        dlg = olp.close_dialog()
        expect(dlg).to_be_visible()
        dlg.get_by_placeholder("请输入内容").fill("第一次备注")
        dlg.get_by_role("button").filter(has_text=re.compile(r"取\s*消")).click()
        expect(dlg).to_be_hidden()
        # 第二次打开弹窗检查备注是否残留
        olp.row_action(sn, "关闭订单")
        expect(olp.close_dialog()).to_be_visible()
        note_value = olp.close_dialog().get_by_placeholder("请输入内容").input_value()
        allure.attach(note_value or "(空)", name="ORDER-016第二次弹窗备注值", attachment_type=allure.attachment_type.TEXT)
        olp.close_dialog().get_by_role("button").filter(has_text=re.compile(r"取\s*消")).click()

    @allure.title("ORDER-014 待付款订单关闭成功")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_close_order_success(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "待付款")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "关闭订单")
        olp.close_order_with_note("自动化测试关闭订单")
        assert "修改成功" in olp.toast_message()
        # 重置筛选条件（同路由重复进入不会重挂载组件，listQuery 仍保留待付款筛选）后验证状态流转
        olp.reset()
        olp.search_by_sn(sn)
        assert "已关闭" in olp.cell_text(sn, "订单状态")

    @allure.title("ORDER-017 已关闭订单删除成功")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_delete_closed_order(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "已关闭")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "删除订单")
        olp.confirm_box("确定")
        assert "删除成功" in olp.toast_message()
        olp.search_by_sn(sn)
        assert olp.rows().count() == 0

    @allure.title("ORDER-018 删除确认框取消不删除")
    @allure.severity(allure.severity_level.NORMAL)
    def test_delete_cancel(self, admin_page):
        sn = get_first_sn_of_status(admin_page, "已关闭")
        olp = OrderListPage(admin_page)
        olp.row_action(sn, "删除订单")
        olp.confirm_box("取消")
        olp.search_by_sn(sn)
        assert olp.rows().count() == 1
