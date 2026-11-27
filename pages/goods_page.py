"""商品模块 PO：商品列表 + 品牌管理（适配 Element Plus 2.12 新版 Select：placeholder 为 span 而非 input 属性）"""
from playwright.sync_api import Page, expect


class Sidebar:
    """左侧菜单导航（子菜单标题 + 菜单项）"""
    def __init__(self, page: Page):
        self.page = page

    def goto(self, menu: str, item: str):
        self.page.locator(".el-sub-menu__title").filter(has_text=menu).first.click()
        self.page.locator(".el-menu-item").filter(has_text=item).first.click()


def dropdown_options(page: Page):
    """当前可见的 Select 下拉选项（teleport 到 body）"""
    return page.locator(".el-select-dropdown:visible .el-select-dropdown__item")


class GoodsListPage:
    def __init__(self, page: Page):
        self.page = page
        self.keyword_input = page.get_by_placeholder("商品名称")
        self.product_sn_input = page.get_by_placeholder("商品货号")
        self.brand_select = page.locator(".el-select__wrapper").filter(has_text="请选择品牌").first
        self.search_btn = page.get_by_role("button", name="查询结果")
        self.reset_btn = page.get_by_role("button", name="重置")
        self.table = page.locator(".el-table__body-wrapper")
        self.total_label = page.locator(".el-pagination__total")
        self.page_size_select = page.locator(".el-pagination .el-select__wrapper")

    def open(self):
        Sidebar(self.page).goto("商品", "商品列表")
        # CI 冷启动下 vite 首次编译组件可能 >10s，放宽断言超时
        expect(self.search_btn).to_be_visible(timeout=30_000)

    def wait_loading(self):
        expect(self.page.locator(".el-loading-mask").first).to_be_hidden(timeout=10_000)

    def rows(self):
        return self.table.locator("tbody tr")

    def search_by_keyword(self, keyword: str):
        self.keyword_input.fill(keyword)
        self.search_btn.click()
        self.wait_loading()

    def reset(self):
        self.reset_btn.click()
        self.wait_loading()

    def open_brand_filter(self):
        self.brand_select.click()
        expect(dropdown_options(self.page).first).to_be_visible()

    def pick_first_brand(self) -> str:
        opt = dropdown_options(self.page).first
        name = opt.inner_text()
        opt.click()
        return name

    def change_page_size(self, size: str):
        self.page_size_select.click()
        expect(dropdown_options(self.page).first).to_be_visible()
        dropdown_options(self.page).filter(has_text=f"{size}条/页").first.click()
        self.wait_loading()


class BrandListPage:
    def __init__(self, page: Page):
        self.page = page
        self.add_btn = page.get_by_role("button", name="添加")

    def open(self):
        Sidebar(self.page).goto("商品", "品牌管理")
        expect(self.add_btn).to_be_visible(timeout=30_000)

    def open_add(self):
        self.add_btn.click()
        self.page.wait_for_url("**/pms/addBrand**", timeout=10_000)


class BrandFormPage:
    """品牌新增表单（/pms/addBrand → BrandDetail.vue，提交按钮为「提交」）"""
    def __init__(self, page: Page):
        self.page = page
        form = page.locator(".el-form")
        self.name_input = form.locator(".el-form-item").filter(has_text="品牌名称").locator("input").first
        self.logo_error = form.locator(".el-form-item").filter(has_text="品牌LOGO").locator(".el-form-item__error")
        self.submit_btn = page.get_by_role("button", name="提交")
        self.reset_btn = page.get_by_role("button", name="重置")

    def fill_name(self, name: str):
        self.name_input.fill(name)

    def submit(self):
        self.submit_btn.click()

    def form_error(self) -> str:
        el = self.page.locator(".el-form-item__error").first
        expect(el).to_be_visible()
        return el.inner_text()

    def toast_message(self, timeout: int = 5000) -> str:
        toast = self.page.locator(".el-message")
        expect(toast.first).to_be_visible(timeout=timeout)
        return toast.first.inner_text()

    def confirm_dialog(self, action: str = "确定"):
        box = self.page.locator(".el-message-box")
        expect(box).to_be_visible()
        box.get_by_role("button", name=action).click()
