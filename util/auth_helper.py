"""登录辅助模块，供各标签页共享二维码登录逻辑"""

import os
import time

import loguru
import qrcode
import requests

from util import GLOBAL_COOKIE_PATH, TEMP_PATH
from util.CookieManager import parse_cookie_list


def generate_qrcode() -> tuple[str | None, str | None]:
    """生成登录二维码，返回 (图片路径, qrcode_key)"""
    headers = {
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0",
    }
    res_json = None
    for _ in range(10):
        res = requests.request(
            "GET",
            "https://passport.bilibili.com/x/passport-login/web/qrcode/generate",
            headers=headers,
        )
        res_json = res.json()
        if res_json.get("code") == 0:
            break
        time.sleep(1)
    else:
        loguru.logger.error(f"二维码生成接口持续返回错误: {res_json}")
        return None, None

    url = res_json["data"]["url"]
    qrcode_key = res_json["data"]["qrcode_key"]
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,  # type: ignore
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    path = os.path.join(TEMP_PATH, "login_qrcode.png")

    qr.make_image(fill_color="black", back_color="white").get_image().save(path)
    return path, qrcode_key


def poll_login(qrcode_key: str) -> tuple[str, list | None]:
    """轮询登录状态，返回 (消息, cookies列表)"""
    headers = {"User-Agent": "Mozilla/5.0"}
    for _ in range(120):  # 轮询60秒，每0.5秒一次
        res = requests.request(
            "GET",
            "https://passport.bilibili.com/x/passport-login/web/qrcode/poll",
            params={"qrcode_key": qrcode_key},
            headers=headers,
            timeout=5,
        )
        poll_res = res.json()
        if poll_res.get("code") != 0:
            time.sleep(0.5)
            continue
        code = poll_res["data"]["code"]
        if code == 0:
            cookie_header = res.headers.get("set-cookie")
            if not cookie_header:
                return "登录响应中缺少 Cookie，请重试。", None
            cookies = parse_cookie_list(cookie_header)
            return "登录成功！", cookies
        if code in (86101, 86090):
            time.sleep(0.5)
            continue
        return f"扫码失败：{poll_res['data']['message']}", None
    return "登录超时，请重试。", None


def complete_login(cookies: list) -> tuple[bool, str]:
    """完成登录，保存 Cookie 到 cookies.json，更新全局 main_request，返回 (成功, 用户名)"""
    try:
        from util import set_main_request
        from util.BiliRequest import BiliRequest

        new_request = BiliRequest(cookies_config_path=GLOBAL_COOKIE_PATH)
        new_request.cookieManager.db.insert("cookie", cookies)
        name = new_request.get_request_name()
        if name and name != "未登录":
            set_main_request(new_request)
            return True, name
        return False, "未登录"
    except Exception as e:
        loguru.logger.exception(f"complete_login 失败: {e}")
        return False, "未登录"
