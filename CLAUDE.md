# CLAUDE.md

本文档为 Claude Code (claude.ai/code) 提供本仓库的代码指导。

## 项目概述

本仓库包含三个与 Bilibili 会员购 (show.bilibili.com) 相关的 Python 项目：

1. **biliTickerBuy** — 主抢票工具，提供 Gradio Web UI 和 CLI 两种使用方式。可通过 PyPI 安装为 `bilitickerbuy`。
2. **Bili_Ticket_Monitor** — 独立的终端余票监控工具（不含抢票功能），单文件脚本。
3. **all_in_bili_ticket** — `biliTickerBuy` 的工作副本/聚合版本，已集成 Monitor 的监控功能。建议优先在此目录下修改。

## 开发命令

### biliTickerBuy / all_in_bili_ticket

```bash
cd all_in_bili_ticket
uv sync

# 启动 Gradio UI（默认模式）
uv run python main.py

# CLI 抢票模式
uv run python main.py buy ./your_config.json
uv run python main.py buy ./your_config.json --interval 500 --https_proxys http://127.0.0.1:8080

# 可编辑安装（提供 btb 命令）
uv pip install -e .
btb
btb buy ./your_config.json

# 构建 PyPI 包
python -m build

# 构建独立可执行文件（需要 pyinstaller~=5.13.2）
pip install pyinstaller~=5.13.2
pyinstaller main.spec

# Docker
docker build -t bilitickerbuy .
docker run -p 7860:7860 -p 5900:5900 bilitickerbuy
```

环境变量配置：`BTB_SERVER_NAME`、`BTB_PORT`、`BTB_SHARE`、`BTB_HTTPS_PROXYS`、`BTB_TIME_START`、`BTB_LOG_DIR`、`BTB_CONFIG_PATH`、`BTB_COOKIES_PATH`，以及通知令牌（`BTB_PUSHPLUSTOKEN`、`BTB_SERVERCHANKEY`、`BTB_BARKTOKEN`、`BTB_NTFY_URL` 等）。

### Bili_Ticket_Monitor

```bash
cd Bili_Ticket_Monitor
pip install -r requirements.txt
python bili_ticket_monitor.py
```

通过修改 `bili_ticket_monitor.py` 文件顶部的常量 `TICKET_ID`、`REFRESH_INTERVAL` 进行配置。

### 测试与代码检查

本仓库**没有测试套件**。唯一的静态分析配置是 mypy（`disable_error_code = ["import-untyped"]`），位于 `pyproject.toml` 中。

## 高层架构

### biliTickerBuy / all_in_bili_ticket

**入口与模式**

`main.py` 为单一入口，使用 `argparse` 子命令分发：
- 无子命令 → `app_cmd.ticker.ticker_cmd` 启动 Gradio Web UI。
- `buy` 子命令 → `app_cmd.buy.buy_cmd` 以无头模式从 JSON 配置文件执行抢票。

**模块职责**

- `tab/` — Gradio UI 标签页。`go.py` 为控制面板，用于上传配置和启动抢票任务；`settings.py` 生成票务配置 JSON；`log.py` 和 `problems.py` 为信息展示页；`monitor.py` 为余票监控页。
- `task/` — 核心业务逻辑。`buy.py` 包含抢票重试循环、倒计时、二维码支付生成和验证码处理，通过 yield 返回状态字符串供 CLI 和 Web 模式消费；`endpoint.py` 管理分布式端点场景下的心跳线程。
- `interface/` — 内部 API 与校验。`common.py` 定义票务配置 JSON 的 `REQUIRED_FIELDS`；`types.py` 存放 `ValidationResult` 和 `BuyTaskRecord` 数据类；`managed_runner.py` 编排多并发任务；`auth.py`、`project.py`、`search.py` 封装 Bilibili API 调用；`monitor.py` 提供票务监控的数据获取与解析。
- `util/` — 基础设施。`BiliRequest.py` 为中央 HTTP 客户端（包装 `requests.Session`），支持**代理轮询**（逗号分隔代理列表，HTTP 412 自动切换）和 Cookie 管理；`CookieManager.py` 将 Cookie 持久化到 JSON；`KVDatabase.py` 基于 TinyDB 的本地配置存储；`TimeUtil.py` 通过 NTP 服务器同步时间；通知模块（`PushPlusUtil.py`、`ServerChanUtil.py`、`BarkUtil.py`、`NtfyUtil.py`、`AudioUtil.py`）在成功/失败时触发推送。

**全局可变状态**

`util/__init__.py` 初始化若干模块级全局变量：
- `main_request`：共享的 `BiliRequest` 实例（从 `ConfigDB` 读取 Cookie 路径）。
- `ConfigDB`：基于 `config.json` 的 `KVDatabase` 实例，位于可执行文件目录。
- `time_service`：带 NTP 同步偏移的 `TimeUtil` 实例。
- `GlobalStatusInstance`：跟踪当前任务名称和活跃端点心跳。

其他代码直接修改这些全局变量（例如 `util.set_main_request()`）。

**路径处理**

代码区分 `EXE_PATH`（可执行文件/包所在目录）和应用临时目录。PyInstaller 环境下使用 `sys._MEIPASS`。`GRADIO_TEMP_DIR` 设置为 `EXE_PATH/tmp/`。

**构建与发布**

- `pyproject.toml` 配置 setuptools，包暴露 `btb` 控制台脚本。
- `main.spec` 为 PyInstaller 规范，收集 Gradio 资源作为数据文件，并强制 `module_collection_mode="py"` 处理 `gradio`、`gradio_calendar`、`gradio_log`。
- `.github/workflows/release.yml` 为五个平台构建 PyInstaller 二进制文件并上传至 GitHub Releases + WebDAV。
- `.github/workflows/publish-pypi.yml` 在版本标签推送时发布到 PyPI。
- `Dockerfile` 安装无头 X11 环境（Xvfb、Fluxbox、x11vnc），使 Gradio 可在无显示器容器内运行。

### Bili_Ticket_Monitor

单文件脚本，轮询 `show.bilibili.com/api/ticket/project/getV2` 并以彩色终端表格展示结果。无测试，包结构仅含 `pyproject.toml` 和 `requirements.txt`。

## 外部资源

- 使用文档（中文，飞书 Wiki）：https://n1x87b5cqay.feishu.cn/wiki/Eg4xwt3Dbiah02k1WqOcVk2YnMd
- Bug 报告 → GitHub Issues；使用问题 → GitHub Discussions
- 相关项目：技能版 (mikumifa/biliTickerSkill)、分布式版 (mikumifa/biliTickerStorm)
