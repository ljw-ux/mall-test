"""商品模块接口用例（API-PRODUCT-001~014）"""
import time

import allure
import pytest

from api.api_client import MallAdminClient, assert_common
from utils.db import db_execute, db_query


def _keyword_prefix() -> str:
    """从库中取真实商品名前3字符作模糊关键词，保证必有命中"""
    row = db_query(
        "SELECT name FROM mall.pms_product WHERE delete_status = 0 ORDER BY LENGTH(name) DESC LIMIT 1"
    )
    assert row, "前置：pms_product 应存在商品数据"
    return row[0][0][:3]


def _real_product_sn() -> str:
    row = db_query("SELECT product_sn FROM mall.pms_product WHERE delete_status = 0 LIMIT 1")
    return row[0][0]


def _real_brand_with_product() -> tuple[int, str]:
    """取存在商品的品牌 id + 该品牌下某商品完整名称（组合查询必有命中）"""
    row = db_query(
        "SELECT brand_id, name FROM mall.pms_product "
        "WHERE delete_status = 0 AND brand_id IS NOT NULL AND name IS NOT NULL LIMIT 1"
    )
    return row[0][0], row[0][1]


def _real_brand() -> tuple[int, str, str]:
    row = db_query("SELECT id, name, first_letter FROM mall.pms_brand LIMIT 1")
    return row[0]


@allure.epic("mall-admin 接口自动化")
@allure.feature("商品管理")
class TestProductQuery:

    @allure.title("API-PRODUCT-001 商品无条件分页查询")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_product_list_paging(self, product_api):
        body = assert_common(product_api.list(page_num=1, page_size=10))
        data = body["data"]
        db_total = db_query("SELECT COUNT(*) FROM mall.pms_product WHERE delete_status = 0")[0][0]
        assert data["total"] == db_total, f"total={data['total']} 应与 DB={db_total} 一致"
        assert len(data["list"]) <= 10
        for key in ("pageNum", "pageSize", "totalPage", "list"):
            assert key in data, f"分页结构应含 {key}"

    @allure.title("API-PRODUCT-002 未授权查询商品列表")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_product_list_unauthorized(self):
        c = MallAdminClient()
        resp = c.get("/product/list", auth=False, params={"pageNum": 1, "pageSize": 5})
        assert_common(resp, code=401)

    @allure.title("API-PRODUCT-003 keyword模糊查询商品")
    def test_product_keyword(self, product_api):
        kw = _keyword_prefix()
        body = assert_common(product_api.list(keyword=kw))
        assert body["data"]["total"] > 0, f"关键词「{kw}」应有命中"
        for item in body["data"]["list"]:
            assert kw in item["name"], f"name「{item['name']}」应含关键词「{kw}」"

    @allure.title("API-PRODUCT-004 productSn精确查询")
    def test_product_by_sn(self, product_api):
        sn = _real_product_sn()
        body = assert_common(product_api.list(productSn=sn))
        assert body["data"]["total"] >= 1
        for item in body["data"]["list"]:
            assert item["productSn"] == sn

    @allure.title("API-PRODUCT-005 publishStatus上架状态过滤")
    def test_product_publish_status(self, product_api):
        body = assert_common(product_api.list(publishStatus=1))
        db_total = db_query("SELECT COUNT(*) FROM mall.pms_product WHERE delete_status = 0 AND publish_status = 1")[0][0]
        assert body["data"]["total"] == db_total
        for item in body["data"]["list"]:
            assert item["publishStatus"] == 1

    @allure.title("API-PRODUCT-006 brandId+keyword组合查询")
    def test_product_combined(self, product_api):
        brand_id, name = _real_brand_with_product()
        body = assert_common(product_api.list(brandId=brand_id, keyword=name))
        assert body["data"]["total"] >= 1
        for item in body["data"]["list"]:
            assert item["brandId"] == brand_id
            assert name in item["name"]

    @allure.title("API-PRODUCT-007 分页参数边界组合")
    def test_product_paging_edges(self, product_api):
        # pageNum=0 / pageSize=0：服务不异常崩溃
        for params in ({"pageNum": 0, "pageSize": 5}, {"pageNum": 1, "pageSize": 0}):
            resp = product_api.list(**params)
            assert resp.status_code == 200
        # pageSize=1：单条
        body = assert_common(product_api.list(page_num=1, page_size=1))
        assert len(body["data"]["list"]) <= 1
        # 页码越界：空列表
        body = assert_common(product_api.list(page_num=9999, page_size=10))
        assert body["data"]["list"] == []

    @allure.title("API-PRODUCT-008 simpleList关键字模糊查询")
    def test_product_simple_list(self, product_api):
        kw = _keyword_prefix()
        body = assert_common(product_api.simple_list(kw))
        assert body["data"], "simpleList 应有命中"
        for item in body["data"]:
            assert kw in item["name"] or kw in item.get("productSn", "")


@allure.epic("mall-admin 接口自动化")
@allure.feature("商品管理")
class TestBrand:

    @allure.title("API-PRODUCT-009 品牌keyword分页查询")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_brand_list(self, product_api):
        _, name, _ = _real_brand()
        kw = name[:2]
        body = assert_common(product_api.brand_list(keyword=kw))
        assert body["data"]["total"] >= 1
        for item in body["data"]["list"]:
            assert kw in item["name"]

    @allure.title("API-PRODUCT-010 品牌详情存在id")
    def test_brand_detail(self, product_api):
        bid, name, letter = _real_brand()
        body = assert_common(product_api.brand_detail(bid))
        assert body["data"]["name"] == name
        assert body["data"]["firstLetter"] == letter

    @allure.title("API-PRODUCT-011 品牌详情不存在id")
    def test_brand_detail_not_exist(self, product_api):
        resp = product_api.brand_detail(99999999)
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"] is None or body["code"] != 200

    @allure.title("API-PRODUCT-012 品牌创建成功并落库校验（自清理）")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_brand_create_with_db(self, product_api):
        name = f"API测试品牌_{time.strftime('%H%M%S')}"
        logo = "http://api-test.local/logo.png"
        story = "接口自动化创建品牌"
        created = None
        try:
            body = assert_common(product_api.brand_create(name, logo, firstLetter="A", brandStory=story))
            assert body["data"] == 1
            row = db_query(
                "SELECT id, name, logo, first_letter, brand_story FROM mall.pms_brand WHERE name = %s", (name,)
            )
            assert row, "落库：pms_brand 应存在新建品牌"
            created = row[0][0]
            assert row[0][1] == name and row[0][2] == logo
            assert row[0][3] == "A" and row[0][4] == story
        finally:
            if created:
                product_api.brand_delete(created)
            assert db_query("SELECT COUNT(*) FROM mall.pms_brand WHERE name = %s", (name,))[0][0] == 0, \
                "清理：用例结束后库中不应有残留品牌"

    @allure.title("API-PRODUCT-013 品牌创建缺失必填字段")
    def test_brand_create_missing_required(self, product_api):
        for desc, payload in (
            ("仅传name缺logo", {"name": "API缺logo品牌"}),
            ("仅传logo缺name", {"logo": "http://api-test.local/logo.png"}),
        ):
            resp = product_api.c.post("/brand/create", json=payload)
            body = resp.json()
            assert resp.status_code == 200
            assert body["code"] == 404, f"{desc} 应返回校验失败 404"
            assert "not be empty" in body["message"], f"{desc} message 应含 not be empty"
            allure.attach(f"{desc}: code={body['code']} message={body['message']}",
                          name="缺必填响应", attachment_type=allure.attachment_type.TEXT)

    @allure.title("API-PRODUCT-014 品牌更新并还原")
    def test_brand_update_restore(self, product_api):
        bid, name, letter = _real_brand()
        orig = db_query("SELECT name, logo, brand_story FROM mall.pms_brand WHERE id = %s", (bid,))[0]
        new_story = f"接口自动化更新_{time.strftime('%H%M%S')}"
        try:
            body = assert_common(product_api.brand_update(bid, orig[0], orig[1], brandStory=new_story))
            assert body["data"] == 1
            assert db_query("SELECT brand_story FROM mall.pms_brand WHERE id = %s", (bid,))[0][0] == new_story
        finally:
            product_api.brand_update(bid, orig[0], orig[1], brandStory=orig[2])
            assert db_query("SELECT brand_story FROM mall.pms_brand WHERE id = %s", (bid,))[0][0] == orig[2], \
                "还原：brand_story 应恢复原值"
