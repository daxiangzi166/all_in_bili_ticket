"""余票监控标签页"""

import threading
import time
from datetime import datetime

import gradio as gr
import loguru

from interface.monitor import (
    TicketStatus,
    detect_meaningful_changes,
    fetch_ticket_status,
    format_for_dataframe,
)
from util import ConfigDB, main_request
from util.Notifier import NotifierConfig, NotifierManager

# 全局监控状态
_monitor_thread: threading.Thread | None = None
_stop_event = threading.Event()
_last_tickets: list[TicketStatus] | None = None
_current_project_name: str = ""
_monitor_status: str = "已停止"  # 已停止 / 运行中 / 风控停止
_status_message: str = ""
_last_df_data: list = []
_last_status_text: str = ""


def _get_login_status_html() -> str:
    """获取登录状态 HTML"""
    try:
        username = main_request.get_request_name()
        if username and username != "未登录":
            return f'<div class="flex items-center gap-2"><span class="btb-badge-emerald">已登录</span><span class="text-sm text-slate-700 dark:text-slate-300">{username}</span></div>'
    except Exception:
        pass
    return '<div class="flex items-center gap-2"><span class="btb-badge-rose">未登录</span><span class="text-sm text-slate-600 dark:text-slate-400">请先扫码登录后再使用监控功能</span></div>'


def _extract_id_from_url(url: str) -> str:
    """从会员购链接中提取项目 ID，如果不是链接则返回原值"""
    if not url or not url.strip():
        return ""
    url = url.strip()
    if "http" in url:
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        extracted = params.get("id", [None])[0]
        if extracted:
            return extracted
    return url


def _on_monitor_login_click():
    """点击扫码登录"""
    from util.auth_helper import generate_qrcode

    img_path, qrcode_key = generate_qrcode()
    if img_path:
        return [
            gr.update(value=img_path, visible=True),
            gr.update(value=_get_login_status_html()),
            qrcode_key,
        ]
    gr.Warning("生成二维码失败", duration=5)
    return [
        gr.update(value="", visible=False),
        gr.update(value=_get_login_status_html()),
        "",
    ]


def _on_monitor_check_login(qrcode_key: str):
    """点击扫码后确认"""
    from util.auth_helper import poll_login, complete_login

    if not qrcode_key:
        return [
            gr.update(value=_get_login_status_html()),
            gr.update(visible=False),
            gr.update(visible=False),
        ]
    msg, cookies = poll_login(qrcode_key)
    if cookies:
        success, name = complete_login(cookies)
        if success:
            gr.Info(f"登录成功：{name}", duration=5)
            return [
                gr.update(value=_get_login_status_html()),
                gr.update(visible=False),
                gr.update(visible=False),
            ]
    gr.Warning(f"登录出现错误：{msg}", duration=5)
    return [
        gr.update(value=_get_login_status_html()),
        gr.update(),
        gr.update(),
    ]


def _monitor_loop(ticket_id: str, interval: int, enable_notify: bool):
    """后台监控循环"""
    global _last_tickets, _current_project_name, _monitor_status, _status_message

    _monitor_status = "运行中"
    _status_message = f"正在监控项目 {ticket_id}"
    loguru.logger.info(f"开始监控项目 {ticket_id}, 刷新间隔 {interval} 秒")

    while not _stop_event.is_set():
        try:
            result = fetch_ticket_status(ticket_id, main_request)

            if not result.success:
                if result.error_msg == "412":
                    _monitor_status = "风控停止"
                    _status_message = "触发 412 风控，监控已自动停止"
                    loguru.logger.warning("监控触发 412 风控，自动停止")
                    _stop_event.set()
                    break
                loguru.logger.warning(f"监控请求失败: {result.error_msg}")
                _status_message = f"请求失败: {result.error_msg} | {datetime.now().strftime('%H:%M:%S')}"
                _stop_event.wait(timeout=interval)
                continue

            _current_project_name = result.project_name

            # 检测状态变化并发送通知
            if enable_notify and _last_tickets is not None:
                changes = detect_meaningful_changes(_last_tickets, result.tickets)
                if changes:
                    title = f"🎫 {_current_project_name} 余票变化提醒"
                    content = "\n".join(changes)
                    try:
                        config = NotifierConfig.from_config_db()
                        manager = NotifierManager.create_from_config(
                            config=config,
                            title=title,
                            content=content,
                            interval_seconds=10,
                            duration_minutes=5,
                        )
                        manager.start_all()
                        loguru.logger.info(f"发送监控通知: {title}")
                    except Exception as e:
                        loguru.logger.error(f"发送通知失败: {e}")

            _last_tickets = result.tickets
            _monitor_status = "运行中"
            _status_message = f"{_current_project_name} | 上次更新: {datetime.now().strftime('%H:%M:%S')}"

        except Exception as e:
            loguru.logger.error(f"监控循环异常: {e}")
            _status_message = f"异常: {e} | {datetime.now().strftime('%H:%M:%S')}"

        _stop_event.wait(timeout=interval)

    _monitor_status = "已停止"
    _status_message = "监控已停止"
    loguru.logger.info("监控循环结束")


def start_monitor(ticket_id: str, interval: float, enable_notify: bool):
    """开始监控"""
    global _monitor_thread, _stop_event, _last_tickets, _current_project_name

    # 登录预检查
    try:
        username = main_request.get_request_name()
        if not username or username == "未登录":
            gr.Warning("当前未登录，请先在页面上方扫码登录")
            return _get_ui_updates()
    except Exception:
        gr.Warning("当前未登录，请先在页面上方扫码登录")
        return _get_ui_updates()

    if not ticket_id or not str(ticket_id).strip():
        gr.Warning("请输入项目 ID")
        return _get_ui_updates()

    ticket_id = str(ticket_id).strip()

    # 如果输入的是 URL，尝试提取 ID
    if "http" in ticket_id:
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(ticket_id)
        params = parse_qs(parsed.query)
        extracted = params.get("id", [None])[0]
        if extracted:
            ticket_id = extracted
        else:
            gr.Warning("无法从链接中提取项目 ID")
            return _get_ui_updates()

    if _monitor_thread is not None and _monitor_thread.is_alive():
        gr.Warning("监控已在运行中")
        return _get_ui_updates()

    # 保存配置
    ConfigDB.insert("monitor_ticket_id", ticket_id)
    ConfigDB.insert("monitor_interval", float(interval))
    ConfigDB.insert("monitor_notify", bool(enable_notify))

    _stop_event.clear()
    _last_tickets = None
    _current_project_name = ""
    _last_df_data = []
    _last_status_text = ""

    _monitor_thread = threading.Thread(
        target=_monitor_loop,
        args=(ticket_id, int(interval), bool(enable_notify)),
        daemon=True,
    )
    _monitor_thread.start()

    gr.Info(f"已开始监控项目 {ticket_id}")
    return _get_ui_updates() + [gr.update(active=True)]


def stop_monitor():
    """停止监控"""
    global _monitor_thread, _stop_event, _last_df_data, _last_status_text

    _stop_event.set()
    if _monitor_thread is not None:
        _monitor_thread.join(timeout=3)
    _monitor_thread = None
    _last_df_data = []
    _last_status_text = ""

    gr.Info("监控已停止")
    return _get_ui_updates() + [gr.update(active=False)]


def _get_df_data():
    """仅获取 DataFrame 数据，供 Timer 自动刷新票种"""
    global _last_tickets, _last_df_data
    if _last_tickets:
        df_data = format_for_dataframe(_last_tickets)
    else:
        df_data = []
    if df_data != _last_df_data:
        _last_df_data = df_data
        return df_data
    return gr.update()


def _get_ui_updates():
    """获取当前 UI 更新，仅在开始/停止/手动刷新时调用"""
    global _monitor_status, _status_message, _last_tickets, _last_df_data, _last_status_text

    if _last_tickets:
        df_data = format_for_dataframe(_last_tickets)
    else:
        df_data = []

    status_color = {
        "已停止": "🔴",
        "运行中": "🟢",
        "风控停止": "🟡",
    }.get(_monitor_status, "⚪")

    status_text = f"## {status_color} 监控状态: {_monitor_status}\n{_status_message}"
    is_running = _monitor_status == "运行中"

    _last_df_data = df_data
    _last_status_text = status_text

    return [
        gr.update(interactive=not is_running),  # ticket_url
        gr.update(interactive=not is_running),  # ticket_id
        gr.update(interactive=not is_running),  # interval
        gr.update(interactive=not is_running),  # notify
        gr.update(
            interactive=not is_running,
            value="开始监控" if not is_running else "监控中...",
        ),  # start_btn
        gr.update(interactive=is_running),  # stop_btn
        gr.update(interactive=is_running),  # refresh_btn
        gr.update(value=status_text),  # status_md
        gr.update(value=df_data),  # dataframe
    ]


def monitor_tab():
    with gr.Column(elem_classes="!gap-5"):
        gr.Markdown(
            """
            <div class="btb-card btb-card-sky">
                <div class="flex flex-wrap items-start justify-between gap-3">
                    <div>
                        <p class="text-lg font-semibold text-slate-900 dark:text-slate-100">余票监控</p>
                        <p class="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-400">
                            实时监控票务状态变化，当票种从售罄变为可售时自动发送通知。
                        </p>
                    </div>
                    <span class="btb-badge-blue">监控</span>
                </div>
            </div>
            """,
            elem_classes="!p-0",
        )

        # 登录状态卡片
        with gr.Column(elem_classes="btb-card"):
            login_status_md = gr.Markdown(
                value=lambda: _get_login_status_html(),
                elem_classes="!p-0",
            )

            with gr.Row(elem_classes="!items-center !gap-3 !flex-wrap"):
                qr_img = gr.Image(label="登录验证码", visible=False)
                check_btn = gr.Button("扫码后点击此按钮", visible=False)
                login_btn = gr.Button("扫码登录")
                qrcode_key_state = gr.State("")

            # 事件绑定
            login_btn.click(
                fn=_on_monitor_login_click,
                outputs=[qr_img, login_status_md, qrcode_key_state],
            )
            check_btn.click(
                fn=_on_monitor_check_login,
                inputs=[qrcode_key_state],
                outputs=[login_status_md, qr_img, check_btn],
            )

        with gr.Row(elem_classes="!items-end !gap-3"):
            ticket_url_ui = gr.Textbox(
                label="项目链接（可选）",
                placeholder="粘贴会员购详情页链接，自动提取 ID",
                value="",
                scale=3,
            )
            ticket_id_ui = gr.Textbox(
                label="项目 ID",
                placeholder="自动提取或手动输入项目 ID",
                value="",
                scale=2,
            )
            interval_ui = gr.Number(
                label="刷新间隔(秒)",
                value=lambda: ConfigDB.get("monitor_interval") or 3,
                minimum=1,
                maximum=60,
                step=1,
                scale=1,
            )
            notify_ui = gr.Checkbox(
                label="状态变化时发送通知",
                value=lambda: ConfigDB.get("monitor_notify") or False,
                scale=1,
            )

        with gr.Row(elem_classes="!items-end !gap-3"):
            start_btn = gr.Button(
                "开始监控",
                elem_classes="!rounded-xl !border !border-emerald-200 !bg-emerald-100 !px-4 !text-emerald-950 !shadow-sm hover:!bg-emerald-200 !transition",
            )
            stop_btn = gr.Button(
                "停止监控",
                interactive=False,
                elem_classes="!rounded-xl !border !border-rose-200 !bg-rose-100 !px-4 !text-rose-950 !shadow-sm hover:!bg-rose-200 !transition",
            )
            refresh_btn = gr.Button(
                "刷新状态",
                interactive=False,
                elem_classes="!rounded-xl !border !border-sky-200 !bg-sky-100 !px-4 !text-sky-950 !shadow-sm hover:!bg-sky-200 !transition",
            )

        status_md = gr.Markdown("## 🔴 监控状态: 已停止\n等待开始监控...")

        dataframe = gr.DataFrame(
            headers=["场次", "票种", "销售状态", "更新时间"],
            label="票种状态",
            interactive=False,
        )

        # Timer：仅自动刷新 DataFrame（票种），其他组件不动
        timer = gr.Timer(value=2, active=False)

        # URL 自动提取 ID
        ticket_url_ui.blur(
            fn=_extract_id_from_url,
            inputs=[ticket_url_ui],
            outputs=[ticket_id_ui],
        )

        # 绑定按钮事件：开始/停止/刷新时更新 UI
        start_btn.click(
            fn=start_monitor,
            inputs=[ticket_id_ui, interval_ui, notify_ui],
            outputs=[
                ticket_url_ui,
                ticket_id_ui,
                interval_ui,
                notify_ui,
                start_btn,
                stop_btn,
                refresh_btn,
                status_md,
                dataframe,
                timer,
            ],
        )

        stop_btn.click(
            fn=stop_monitor,
            outputs=[
                ticket_url_ui,
                ticket_id_ui,
                interval_ui,
                notify_ui,
                start_btn,
                stop_btn,
                refresh_btn,
                status_md,
                dataframe,
                timer,
            ],
        )

        refresh_btn.click(
            fn=lambda: _get_ui_updates() + [gr.update()],
            outputs=[
                ticket_url_ui,
                ticket_id_ui,
                interval_ui,
                notify_ui,
                start_btn,
                stop_btn,
                refresh_btn,
                status_md,
                dataframe,
                timer,
            ],
        )

        timer.tick(
            fn=_get_df_data,
            outputs=[dataframe],
        )
