# all_in_bili_ticket

Bilibili 会员购抢票与余票监控聚合工具，整合 [biliTickerBuy](https://github.com/mikumifa/biliTickerBuy) 的抢票功能与 [Bili_Ticket_Monitor](https://github.com/TaiMiao/Bili_Ticket_Monitor) 的监控功能，在 Gradio Web UI 中统一操作。

## 功能特性

- **抢票模式**：支持命令行与 Gradio Web UI 两种使用方式，可配置多购票人、地址、票档
- **余票监控**：独立监控标签页，后台自动轮询票务状态，票种变化时自动推送通知（PushPlus、ServerChan、Bark、Ntfy 等）
- **扫码登录**：跨标签页共享登录状态，支持 Cookie 导入
- **链接自动提取**：粘贴会员购详情页链接自动提取项目 ID
- **代理轮换**：支持多代理配置，触发 412 风控时自动切换

## 安装

### 方式一：uv（推荐）

```bash
git clone https://github.com/daxiangzi166/all_in_bili_ticket.git
cd all_in_bili_ticket
uv sync
```

### 方式二：pip

```bash
git clone https://github.com/daxiangzi166/all_in_bili_ticket.git
cd all_in_bili_ticket
pip install -r requirements.txt
```

## 使用

### Web UI（默认）

```bash
uv run python main.py
# 或
python main.py
```

浏览器自动打开 `http://127.0.0.1:7860`，包含三个标签页：
- **抢票**：上传配置、启动抢票任务
- **余票监控**：输入项目 ID 或链接，启动后台监控
- **设置**：生成抢票配置 JSON

### CLI 抢票模式

```bash
python main.py buy ./your_config.json
python main.py buy ./your_config.json --interval 500 --https_proxys http://127.0.0.1:8080
```

### 可编辑安装

```bash
pip install -e .
btb
btb buy ./your_config.json
```

## 环境变量

| 变量 | 说明 |
|------|------|
| `BTB_SERVER_NAME` | 服务器地址，默认 `0.0.0.0` |
| `BTB_PORT` | 端口，默认 `7860` |
| `BTB_SHARE` | 是否创建 Gradio 共享链接 |
| `BTB_HTTPS_PROXYS` | HTTPS 代理，逗号分隔 |
| `BTB_PUSHPLUSTOKEN` | PushPlus 通知 Token |
| `BTB_SERVERCHANKEY` | ServerChan 通知 Key |
| `BTB_BARKTOKEN` | Bark 通知 Token |
| `BTB_NTFY_URL` | Ntfy 通知 URL |

## 从 Release 下载可执行文件

每次推送 `v*` 标签时，GitHub Actions 会自动构建以下平台的可执行文件：

| 平台 | 架构 | 文件名 |
|------|------|--------|
| Linux | AMD64 | `all_in_bili_ticket-linux-amd64.tar.gz` |
| Linux | ARM64 | `all_in_bili_ticket-linux-arm64.tar.gz` |
| Windows | AMD64 | `all_in_bili_ticket-windows-amd64.zip` |

下载后解压直接运行，无需安装 Python。

## 技术架构

```
main.py              入口，argparse 分发给 app_cmd/
app_cmd/
  ticker.py          Gradio UI 入口
  buy.py             CLI 抢票入口
tab/
  go.py              抢票控制面板
  settings.py        票务配置生成
  monitor.py         余票监控标签页
task/
  buy.py             抢票重试循环、倒计时、支付 QR
interface/
  monitor.py         监控数据获取与解析
  auth.py            Bilibili API 封装
util/
  BiliRequest.py     HTTP 客户端（代理轮换、Cookie 管理）
  auth_helper.py     二维码登录逻辑（跨标签页共享）
```

## 项目来源

本项目基于以下两个 MIT 协议项目修改整合：

- **[biliTickerBuy](https://github.com/mikumifa/biliTickerBuy)** by [mikumifa](https://github.com/mikumifa) — MIT License  
  提供核心抢票逻辑、Gradio UI 框架、Bilibili API 封装

- **[Bili_Ticket_Monitor](https://github.com/TaiMiao/Bili_Ticket_Monitor)** by [TaiMiao](https://github.com/TaiMiao) — MIT License  
  提供余票监控功能、终端表格渲染、票务状态解析

修改内容：
- 将 Monitor 功能以独立标签页形式集成到 biliTickerBuy 的 Gradio UI 中
- 提取二维码登录逻辑到 `util/auth_helper.py`，实现跨标签页共享
- 优化监控页面刷新策略：登录状态按需刷新、监控状态仅在开始/停止时刷新、票种表格独立定时刷新
- 票务配置支持粘贴链接自动提取项目 ID

## 开源协议

[MIT License](LICENSE)

保留原始项目版权声明：
- Copyright (c) 2023 mikumifa (biliTickerBuy)
- Copyright (c) 2024 TaiMiao (Bili_Ticket_Monitor)
