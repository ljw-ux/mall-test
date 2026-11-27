"""订单模块 PO：订单列表 + 发货页（适配 Element Plus 2.12 新版 Select）"""
from playwright.sync_api import Page, expect


def dropdown_options(page: Page):
    """当前可见的 Select 下拉选项（teleport 到 body）"""
    return page.locator(".el-select-dropdown:visible .el-select-dropdown__item")


class OrderListPage:
    def __init__(self, page: Page):
        self.page = page
        self.order_sn_input = page.get_by_placeholder("订单编号")
        self.receiver_input = page.get_by_placeholder("收货人姓名/手机号码")
        self.search_btn = page.get_by_role("button", name="查询搜索")
        self.reset_btn = page.get_by_role("button", name="重置")
        self.table = page.locator(".el-table__body-wrapper")
        self.batch_select = page.locator(".batch-operate-container .el-select__wrapper")
        self.batch_confirm_btn = page.locator(".batch-operate-container").get_by_role("button", name="确定")

    def open(self):
        self.page.locator(".el-sub-menu__title").filter(has_text="订单").first.click()
        self.page.locator(".el-menu-item").filter(has_text="订单列表").first.click()
        # CI 冷启动下 vite 首次编译组件可能 >10s，放宽断言超时
        expect(self.search_btn).to_be_visible(timeout=30_000)
        self.wait_loading()

    def wait_loading(self):
        expect(self.page.locator(".el-loading-mask").first).to_be_hidden(timeout=10_000)

    def rows(self):
        return self.table.locator("tbody tr")

    def search_by_sn(self, sn: str):
        self.order_sn_input.fill(sn)
        self.search_btn.click()
        self.wait_loading()

    def reset(self):
        self.reset_btn.click()
        self.wait_loading()

    def filter_status(self, status_label: str):
        form_item = self.page.locator(".el-form-item").filter(has_text="订单状态").first
        form_item.locator(".el-select__wrapper").first.click()
        expect(dropdown_options(self.page).first).to_be_visible()
        dropdown_options(self.page).filter(has_text=status_label).first.click()
        self.search_btn.click()
        self.wait_loading()

    def row_action(self, sn: str, action: str):
        """对指定订单编号所在行点击操作按钮（查看订单/订单发货/关闭订单/删除订单）"""
        row = self.rows().filter(has_text=sn)
        row.get_by_role("button", name=action).click()

    def batch_operate(self, option: str):
        self.batch_select.click()
        expect(dropdown_options(self.page).first).to_be_visible()
        dropdown_options(self.page).filter(has_text=option).first.click()
        self.batch_confirm_btn.click()

    def close_dialog(self):
        return self.page.locator(".el-dialog").filter(has_text="关闭订单")

    def close_order_with_note(self, note: str = ""):
        dlg = self.close_dialog()
        expect(dlg).to_be_visible()
        dlg.get_by_placeholder("请输入内容").fill(note)
        dlg.get_by_role("button", name="确 定").click()

    def confirm_box(self, action: str = "确定"):
        box = self.page.locator(".el-message-box")
        expect(box).to_be_visible()
        box.get_by_role("button", name=action).click()

    def toast_message(self, timeout: int = 5000) -> str:
        toast = self.page.locator(".el-message")
        expect(toast.first).to_be_visible(timeout=timeout)
        return toast.first.inner_text()

    def cell_text(self, sn: str, column_header: str) -> str:
        """按表头名取指定订单行单元格文本"""
        header_cells = self.page.locator(".el-table__header-wrapper th")
        idx = None
        for i in range(header_cells.count()):
            if column_header in header_cells.nth(i).inner_text():
                idx = i
                break
        row = self.rows().filter(has_text=sn)
        return row.locator("td").nth(idx).inner_text() if idx is not None else ""


class DeliverOrderPage:
    def __init__(self, page: Page):
        self.page = page
        self.confirm_btn = page.get_by_role("button", name="确定")
        self.cancel_btn = page.get_by_role("button", name="取消")

    def rows(self):
        return self.page.locator(".el-table__body-wrapper tbody tr")

    def select_company(self, row_index: int, company: str):
        self.rows().nth(row_index).locator(".el-select__wrapper").first.click()
        expect(dropdown_options(self.page).first).to_be_visible()
        dropdown_options(self.page).filter(has_text=company).first.click()

    def fill_delivery_sn(self, row_index: int, sn: str):
        self.rows().nth(row_index).locator(".el-input .el-input__inner").fill(sn)

    def confirm(self):
        self.confirm_btn.click()

    def confirm_box(self, action: str = "确定"):
        box = self.page.locator(".el-message-box")
        expect(box).to_be_visible()
        box.get_by_role("button", name=action).click()

    def toast_message(self, timeout: int = 5000) -> str:
        toast = self.page.locator(".el-message")
        expect(toast.first).to_be_visible(timeout=timeout)
        return toast.first.inner_text()
