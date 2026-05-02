"""票务监控业务逻辑"""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import loguru


@dataclass
class TicketStatus:
    """单个票种的状态"""

    name: str
    screen_name: str
    status: str
    updated_at: str


@dataclass
class MonitorResult:
    """监控结果"""

    project_name: str
    tickets: List[TicketStatus]
    success: bool
    error_msg: str = ""


def fetch_ticket_status(ticket_id: str, request) -> MonitorResult:
    """
    获取票务状态

    Args:
        ticket_id: 项目 ID
        request: BiliRequest 实例 (util.main_request)

    Returns:
        MonitorResult 包含项目名和票种状态列表
    """
    try:
        url = f"https://show.bilibili.com/api/ticket/project/getV2?version=134&id={ticket_id}"
        prev_count = request.request_count
        response = request.get(url)
        payload = response.json()

        # 如果 request_count 增加了，说明请求过程中遇到了 412 风控
        if request.request_count > prev_count:
            return MonitorResult(
                project_name="",
                tickets=[],
                success=False,
                error_msg="412",
            )

        data = payload.get("data", {})
        if not data:
            return MonitorResult(
                project_name="", tickets=[], success=False, error_msg="未获取到数据"
            )

        project_name = data.get("name", "未知项目")
        tickets = []

        for screen in data.get("screen_list", []):
            screen_name = screen.get("screen_name", "")
            for ticket in screen.get("ticket_list", []):
                ticket_name = ticket.get("desc", "")
                status = ticket.get("sale_flag", {}).get("display_name", "未知")
                tickets.append(
                    TicketStatus(
                        name=ticket_name,
                        screen_name=screen_name,
                        status=status,
                        updated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    )
                )

        return MonitorResult(project_name=project_name, tickets=tickets, success=True)

    except Exception as e:
        loguru.logger.error(f"获取票务状态失败: {e}")
        return MonitorResult(
            project_name="", tickets=[], success=False, error_msg=str(e)
        )


def format_for_dataframe(tickets: List[TicketStatus]) -> List[List[str]]:
    """将 TicketStatus 列表格式化为 DataFrame 数据"""
    return [
        [t.screen_name, t.name, _status_with_emoji(t.status), t.updated_at]
        for t in tickets
    ]


def _status_with_emoji(status: str) -> str:
    """为状态添加 emoji 标识"""
    status_map = {
        "预售中": "🟢 预售中",
        "可售": "🟢 可售",
        "已售罄": "🔴 已售罄",
        "已停售": "🔴 已停售",
        "不可售": "🔴 不可售",
        "未开售": "🔴 未开售",
        "暂时售罄": "🟡 暂时售罄",
        "库存紧张": "🟡 库存紧张",
        "下架": "🔴 下架",
        "已取消": "🔴 已取消",
    }
    return status_map.get(status, f"⚪ {status}")


def detect_meaningful_changes(
    old_tickets: Optional[List[TicketStatus]], new_tickets: List[TicketStatus]
) -> List[str]:
    """
    检测有意义的状态变化

    Returns:
        变化描述列表
    """
    if not old_tickets:
        return []

    changes = []
    old_map = {(t.screen_name, t.name): t.status for t in old_tickets}

    for ticket in new_tickets:
        key = (ticket.screen_name, ticket.name)
        if key in old_map:
            old_status = old_map[key]
            if old_status != ticket.status:
                changes.append(
                    f"{ticket.screen_name} {ticket.name}: {old_status} → {ticket.status}"
                )
        else:
            changes.append(
                f"新增票种: {ticket.screen_name} {ticket.name} ({ticket.status})"
            )

    return changes


_UNSALE_STATUSES = {
    "已售罄",
    "已停售",
    "不可售",
    "未开售",
    "暂时售罄",
    "下架",
    "已取消",
}


def is_sale_status(status: str) -> bool:
    """判断是否为可售状态"""
    return status not in _UNSALE_STATUSES
