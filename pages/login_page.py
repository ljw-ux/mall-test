"""登录页 PO：元素定位 + 页面操作"""
from playwright.sync_api import Page, expect


class LoginPage:
    def __init__(self, page: Page):
        self.page = page
        self.username_input = page.get_by_placeholder("请输入用户名")
        self.password_input = page.get_by_placeholder("请输入密码")
        self.login_btn = page.get_by_role("button", name="登录")
        self.experience_btn = page.get_by_role("button", name="获取体验账号")

    def open(self):
        self.page.goto("/#/login")
        expect(self.username_input).to_be_visible()

    def login(self, username: str, password: str, press_enter: bool = False):
        self.username_input.fill(username)
        self.password_input.fill(password)
        if press_enter:
            self.password_input.press("Enter")
        else:
            self.login_btn.click()

    # —— 断言辅助 ——
    def username_error(self) -> str:
        """用户名 el-form-item 校验错误文案"""
        el = self.page.locator(".el-form-item__error").filter(has_text="用户名")
        expect(el).to_be_visible()
        return el.inner_text()

    def password_error(self) -> str:
        el = self.page.locator(".el-form-item__error").filter(has_text="密码")
        expect(el).to_be_visible()
        return el.inner_text()

    def toast_message(self, timeout: int = 5000) -> str:
        """全局 ElMessage 提示文案"""
        toast = self.page.locator(".el-message")
        expect(toast.first).to_be_visible(timeout=timeout)
        return toast.first.inner_text()

    def expect_login_success(self):
        """登录成功：URL 离开 login 路由且首页仪表盘关键元素可见"""
        self.page.wait_for_url(lambda url: "/#/login" not in url, timeout=10_000)
        expect(self.page.get_by_text("今日订单总数")).to_be_visible(timeout=10_000)
