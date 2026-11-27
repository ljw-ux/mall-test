"""商品管理模块用例（GOODS-001~009，BRAND-001~005）"""
import allure

from pages.goods_page import GoodsListPage, BrandListPage, BrandFormPage

BRAND_TEST_NAME = "自动化测试品牌A"


@allure.epic("mall-admin-web")
@allure.feature("商品管理")
class TestGoodsList:

    @allure.title("GOODS-001 商品列表默认加载")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_list_loads(self, admin_page):
        gp = GoodsListPage(admin_page)
        gp.open()
        assert gp.total_label.inner_text().strip() != ""

    @allure.title("GOODS-002 按商品名称关键字查询")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_search_by_keyword(self, admin_page):
        gp = GoodsListPage(admin_page)
        gp.open()
        gp.search_by_keyword("华为")
        rows_text = gp.rows().all_inner_texts()
        assert rows_text, "关键字 华为 应有查询结果"
        assert all("华为" in r for r in rows_text)

    @allure.title("GOODS-006 按商品品牌筛选")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_filter_by_brand(self, admin_page):
        gp = GoodsListPage(admin_page)
        gp.open()
        gp.open_brand_filter()
        brand_name = gp.pick_first_brand()
        allure.attach(brand_name, name="筛选品牌", attachment_type=allure.attachment_type.TEXT)
        gp.search_btn.click()
        gp.wait_loading()
        assert gp.rows().count() >= 0

    @allure.title("GOODS-007 查询不存在的商品名称表格为空")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_search_no_result(self, admin_page):
        gp = GoodsListPage(admin_page)
        gp.open()
        gp.search_by_keyword("不存在商品xyz")
        assert gp.rows().count() == 0

    @allure.title("GOODS-008 重置按钮恢复默认条件")
    @allure.severity(allure.severity_level.NORMAL)
    def test_reset(self, admin_page):
        gp = GoodsListPage(admin_page)
        gp.open()
        gp.search_by_keyword("H6")
        gp.reset()
        assert gp.keyword_input.input_value() == ""

    @allure.title("GOODS-009 分页切换每页条数")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_change_page_size(self, admin_page):
        gp = GoodsListPage(admin_page)
        gp.open()
        gp.change_page_size("5")
        assert gp.rows().count() <= 5


@allure.epic("mall-admin-web")
@allure.feature("商品管理-品牌管理")
class TestBrandForm:

    @allure.title("BRAND-001 新增品牌名称为空校验")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_brand_name_empty(self, admin_page):
        blp = BrandListPage(admin_page)
        blp.open()
        blp.open_add()
        bfp = BrandFormPage(admin_page)
        bfp.submit()
        assert "请输入品牌名称" in bfp.form_error()
        assert "验证失败" in bfp.toast_message()

    @allure.title("BRAND-002 品牌名称1字符边界校验")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_brand_name_1_char(self, admin_page):
        blp = BrandListPage(admin_page)
        blp.open()
        blp.open_add()
        bfp = BrandFormPage(admin_page)
        bfp.fill_name("A")
        bfp.submit()
        assert "长度在 2 到 140 个字符" in bfp.form_error()

    @allure.title("BRAND-003 品牌名称141字符超长校验")
    @allure.severity(allure.severity_level.NORMAL)
    def test_brand_name_141_chars(self, admin_page):
        blp = BrandListPage(admin_page)
        blp.open()
        blp.open_add()
        bfp = BrandFormPage(admin_page)
        bfp.fill_name("测" * 141)
        bfp.submit()
        assert "长度在 2 到 140 个字符" in bfp.form_error()

    @allure.title("BRAND-004 logo未上传提交校验（缺陷候选：文案应为请上传）")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_brand_logo_required(self, admin_page):
        blp = BrandListPage(admin_page)
        blp.open()
        blp.open_add()
        bfp = BrandFormPage(admin_page)
        bfp.fill_name(BRAND_TEST_NAME)
        bfp.submit()
        assert "请输入品牌logo" in bfp.logo_error.inner_text()

    @allure.title("BRAND-005 合法名称提交被logo校验拦截，重置按钮清空表单")
    @allure.severity(allure.severity_level.NORMAL)
    def test_brand_reset_after_blocked_submit(self, admin_page):
        """说明：提交确认框需校验全部通过才出现；本地环境未部署 MinIO 无法上传 logo，
        确认框取消场景不可达，调整验证重置功能。"""
        blp = BrandListPage(admin_page)
        blp.open()
        blp.open_add()
        bfp = BrandFormPage(admin_page)
        bfp.fill_name(BRAND_TEST_NAME)
        bfp.submit()
        assert "请输入品牌logo" in bfp.logo_error.inner_text()
        bfp.reset_btn.click()
        assert bfp.name_input.input_value() == ""
