# 专利分析工作台

面向国内专利组合、状态、费用和维持的分析工作台。当前仓库是独立新项目，演示数据全部为模拟。

本项目使用 [MIT License](LICENSE)。本项目可能不会再更新。

## 启动

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

另开一个终端：

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://127.0.0.1:5173

设计稿在 `design/专利分析工作台-设计稿.html`。
