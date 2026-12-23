# 专利分析工作台

面向国内专利组合、状态、费用和维持的分析工作台。当前仓库是独立新项目，演示数据全部为模拟。

本项目使用 [MIT License](LICENSE)。本项目可能不会再更新。

## 功能亮点

- **通用部署**：一家公司独立部署一套。换组织名称、主体、台账列名和代理价目即可使用，不绑定单一企业口径。
- **分析工作台**：按总览、专利分析、商务分析、作业配置展开。首页同时看全年费用预测、预算执行和还可以用的额度。
- **专利分析**：组合看件数、类型、主体和申请趋势；状态看阶段漏斗；维持经营看年费阶段、放弃、届满和下期应缴；案件台账可检索并打开年费时间线。
- **商务分析**：拆开申请费、维持费、预算执行和账单核对。费用区分已发生与待发生，预算按主体对照全年预测。
- **图表下钻**：趋势用柱状图，构成用饼图，主体和阶段用横向条形。点击图表可查看对应案件明细，并导出 Excel。
- **经营调配**：组织、主体、年度预算和预测申请件数放在同一页。主体可增加、删除，删除后案件归入未归属。
- **费用规则**：年费和申请官费按国内现行标准计算，含费减；代理费和服务费按本组织价目配置。
- **数据接入**：台账按 `backend/config/mapping.json` 导入，案件编号覆盖、未出现的案件保留。演示数据全部为模拟。

下面截图来自当前模拟演示环境：澄川科技集团，截至日 2026-12-18。

### 分析工作台

首页同时给出全年费用预测、预算执行和还可以用。

![分析工作台首页](docs/screenshots/01-workbench.png)

### 专利分析

组合看件数、类型构成和申请趋势。

![组合分析](docs/screenshots/02-portfolio.png)

状态看阶段漏斗和案件状态分布。

![状态分析](docs/screenshots/03-status.png)

维持经营看年费阶段、放弃、届满和下期应缴。

![维持经营](docs/screenshots/04-maintain.png)

案件台账可打开单件年费时间线。

![案件年费时间线](docs/screenshots/05-case.png)

### 商务分析

费用分析拆开申请费、维持费，并区分已发生与待发生。

![费用分析](docs/screenshots/06-fees.png)

预算执行按主体对照全年预测，并标出结余或超出。

![预算执行](docs/screenshots/07-budget.png)

### 图表下钻

点击图表可查看对应案件明细，并导出 Excel。

![图表下钻明细](docs/screenshots/08-drill.png)

### 经营调配

组织、主体、年度预算和预测申请件数放在同一页。主体可增加、删除。

![经营调配：组织与主体](docs/screenshots/09-alloc.png)

![经营调配：预算与申请件数](docs/screenshots/10-alloc-plans.png)

### 费用规则

申请官费、代理价目和年费阶梯集中维护。

![规则参数](docs/screenshots/11-rules.png)

### 数据接入

台账列名按配置映射导入，当前库件数可直接核对。

![数据接入](docs/screenshots/12-ingest.png)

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
