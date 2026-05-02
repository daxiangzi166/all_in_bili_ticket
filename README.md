# all_in_bili_ticket

Bilibili 会员购抢票与余票监控聚合工具，基于 [biliTickerBuy](https://github.com/mikumifa/biliTickerBuy) 与 [Bili_Ticket_Monitor](https://github.com/TaiMiao/Bili_Ticket_Monitor) 整合修改而来。

## 功能

- **抢票模式**：支持命令行与 Gradio Web UI 两种使用方式
- **余票监控**：独立监控标签页，票种状态自动刷新，变化时自动推送通知
- **扫码登录**：跨标签页共享登录状态
- **票务配置**：粘贴会员购链接自动提取项目 ID

## 安装

```bash
# 克隆仓库
git clone https://github.com/YOUR_USERNAME/all_in_bili_ticket.git
cd all_in_bili_ticket

# 使用 uv 安装依赖（推荐）
uv sync

# 或使用 pip
pip install -r requirements.txt
```

## 使用

```bash
# 启动 Gradio Web UI
uv run python main.py

# 或
python main.py

# CLI 抢票模式
python main.py buy ./your_config.json
```

## 开源协议

本项目基于以下两个 MIT 协议项目修改：

- [biliTickerBuy](https://github.com/mikumifa/biliTickerBuy) by mikumifa — MIT License
- [Bili_Ticket_Monitor](https://github.com/TaiMiao/Bili_Ticket_Monitor) by TaiMiao — MIT License

本项目的修改部分同样遵循 MIT 协议。
