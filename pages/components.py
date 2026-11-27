"""Element Plus 通用组件操作助手（EP 2.12 el-select 为 div 结构，无 placeholder 属性）"""
from playwright.sync_api import Page, expect


def el_select(page: Page, trigger, option_text: str, multiple: bool = False):
    """点击 el-select 触发器并选择选项

    trigger: 已定位的 .el-select__wrapper locator
    option_text: 选项文本（精确匹配）
    """
    trigger.click()
    dropdown = page.locator(".el-select-dropdown:visible")
    expect(dropdown.first).to_be_visible()
    item = dropdown.locator(".el-select-dropdown__item").filter(has_text=option_text)
    item.first.click()


def el_select_in_form(page: Page, form_item_label: str, option_text: str):
    """在指定 label 的 el-form-item 内操作 el-select（用于页面多个「全部」下拉的场景）"""
    form_item = page.locator(".el-form-item").filter(has_text=form_item_label).first
    trigger = form_item.locator(".el-select__wrapper")
    el_select(page, trigger, option_text)


def toast_message(page: Page, timeout: int = 5000) -> str:
    """全局 ElMessage 提示文案"""
    toast = page.locator(".el-message")
    expect(toast.first).to_be_visible(timeout=timeout)
    return toast.first.inner_text()


def confirm_box(page: Page, action: str = "确定"):
    """ElMessageBox 确认框按钮（按钮文案可能带空格，如「确 定」）"""
    box = page.locator(".el-message-box")
    expect(box).to_be_visible()
    btn = box.get_by_role("button").filter(has_text=action.replace(" ", ""))
    btn.first.click()
