"""接口测试 fixtures：API 客户端（自动登录）+ 订单种子数据保障"""
import allure
import pytest

from api.api_client import MallAdminClient
from api.interfaces.login_api import LoginApi
from api.interfaces.order_api import OrderApi
from api.interfaces.product_api import ProductApi
from utils.db import db_execute, db_query


@pytest.fixture(scope="session")
def client() -> MallAdminClient:
    c = MallAdminClient()
    resp = c.login()
    assert resp.json().get("code") == 200, "接口测试前置：admin 登录失败"
    return c


@pytest.fixture(scope="session")
def login_api(client) -> LoginApi:
    return LoginApi(client)


@pytest.fixture(scope="session")
def product_api(client) -> ProductApi:
    return ProductApi(client)


@pytest.fixture(scope="session")
def order_api(client) -> OrderApi:
    return OrderApi(client)


@pytest.fixture(scope="session", autouse=True)
def ensure_seed_orders():
    """接口用例（发货/关闭/删除）会真实消耗订单数据，按 UI 阶段结论保障各状态存量，
    不足时从已发货/已完成订单转化，保证套件可重复执行。"""
    allure.step("前置：保障种子订单存量（待付款≥2/待发货≥6/已关闭≥3）")
    needs = {0: 2, 1: 6, 4: 3}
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
