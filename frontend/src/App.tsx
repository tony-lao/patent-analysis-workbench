import { useEffect, useMemo, useState } from "react";
import {
  addEntity,
  deleteEntity,
  exportUrl,
  fetchAlloc,
  fetchBills,
  fetchCase,
  fetchCases,
  fetchImports,
  fetchMapping,
  fetchOverview,
  saveAlloc,
  saveRules,
  uploadBills,
  uploadLedger,
  type CaseRow,
  type Overview
} from "./api";
import { ColChart, GroupColChart, HBars, PieChart } from "./charts";

const NAV = [
  { group: "总览", items: [["home", "分析工作台"]] },
  { group: "专利分析", items: [["portfolio", "组合分析"], ["status", "状态分析"], ["maintain", "维持经营"], ["cases", "案件台账"]] },
  { group: "商务分析", items: [["fees", "费用分析"], ["apply", "申请费"], ["annuity", "维持费"], ["budget", "预算执行"], ["bills", "账单核对"]] },
  { group: "作业与配置", items: [["alloc", "经营调配"], ["ingest", "数据接入"], ["rules", "规则参数"]] }
] as const;

const TITLES: Record<string, [string, string]> = {
  home: ["分析工作台", "从组合、状态、费用、维持四处总览，再下钻到专题。"],
  portfolio: ["组合分析", "看件数、类型、主体和申请趋势。"],
  status: ["状态分析", "看阶段漏斗和案件状态明细。"],
  maintain: ["维持经营", "看年费阶段、放弃、届满和下期应缴。"],
  cases: ["案件台账", "检索当前案件，打开抽屉看年费时间线。"],
  fees: ["费用分析", "申请费与维持费的实际、预测，以及已发生 / 待发生。"],
  apply: ["申请费", "申请量、官费净额、代理费和计划件数。"],
  annuity: ["维持费", "常规官费、办登官费和服务费。"],
  budget: ["预算执行", "年度预算与全年预测对比。"],
  bills: ["账单核对", "已出账金额、匹配结果和差异。"],
  alloc: ["经营调配", "在同一页维护组织、主体、年度预算和预测件数。主体可增加、删除。"],
  ingest: ["数据接入", "导入台账与账单。第一期映射使用配置文件。"],
  rules: ["规则参数", "年费用国内现行标准，代理费和服务费为本组织模拟价。"]
};

const STAGE_ORDER = ["申报前", "在审", "办登", "维持", "维持待终止", "届满", "其他停止"];

function wan(n: number | null | undefined) {
  return (n ?? 0).toFixed(1);
}
function yuan(n: number) {
  return Math.round(n).toLocaleString("en-US");
}

export default function App() {
  const [page, setPage] = useState("home");
  const [entity, setEntity] = useState("全部主体");
  const [year, setYear] = useState("2026");
  const [quarters, setQuarters] = useState([1, 2, 3, 4]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("全部类型");
  const [statusFilter, setStatusFilter] = useState("全部状态");
  const [drill, setDrill] = useState<{ title: string; slice: string; rows: CaseRow[] } | null>(null);
  const [detail, setDetail] = useState<CaseRow | null>(null);
  const [alloc, setAlloc] = useState<any>(null);
  const [imports, setImports] = useState<any[]>([]);
  const [bills, setBills] = useState<any[]>([]);
  const [mapping, setMapping] = useState<Record<string, unknown>>({});
  const [planEntity, setPlanEntity] = useState("智造");
  const [casePage, setCasePage] = useState(1);

  const analysis = !["alloc", "ingest", "rules"].includes(page);

  async function reload() {
    try {
      setError("");
      const data = await fetchOverview(entity, year, quarters);
      setOverview(data);
      if (page === "cases") {
        const params: Record<string, string> = { year };
        if (entity !== "全部主体") params.entity = entity;
        if (typeFilter !== "全部类型") params.patent_type = typeFilter;
        if (statusFilter !== "全部状态") params.status = statusFilter;
        if (query) params.q = query;
        setCases((await fetchCases(params)).items);
      }
      if (page === "alloc" || page === "rules") setAlloc(await fetchAlloc());
      if (page === "ingest") {
        setImports((await fetchImports()).items);
        setMapping(await fetchMapping());
      }
      if (page === "bills") setBills((await fetchBills()).items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    setCasePage(1);
    reload();
  }, [page, entity, year, quarters.join(","), typeFilter, statusFilter]);

  const entities = useMemo(() => overview?.by_entity.filter((e) => !e.locked) ?? [], [overview]);

  async function openDrill(slice: string, title: string) {
    const params: Record<string, string> = { slice, year };
    if (entity !== "全部主体") params.entity = entity;
    const data = await fetchCases(params);
    setDetail(null);
    setDrill({ title, slice, rows: data.items });
  }

  async function openCase(caseNo: string) {
    setDetail(await fetchCase(caseNo));
  }

  function download(slice: string) {
    window.location.href = exportUrl(slice, year, entity);
  }

  if (!overview) {
    return <div className="content">{error || "正在加载模拟台账…"}</div>;
  }

  const typeSlices = ["发明", "实用新型", "外观设计"].map((label) => ({
    label,
    value: overview.types[label] || 0,
    display: `${(overview.types[label] || 0).toLocaleString("en-US")} 件`
  }));
  const feeSlices = [
    { label: "申请官费净额", value: overview.apply_official_wan, display: `${wan(overview.apply_official_wan)} 万` },
    { label: "申请代理费", value: overview.apply_agency_wan, display: `${wan(overview.apply_agency_wan)} 万` },
    { label: "维持官费", value: overview.maint_official_wan, display: `${wan(overview.maint_official_wan)} 万` },
    { label: "年费服务费", value: overview.maint_service_wan, display: `${wan(overview.maint_service_wan)} 万` }
  ];
  const occurredPct = overview.forecast_wan ? (overview.occurred_wan / overview.forecast_wan) * 100 : 0;

  return (
    <div className="app">
      <aside className="side">
        <div className="brand">
          <div className="kicker">模拟数据 · 独立部署</div>
          <h1>专利分析工作台</h1>
          <p>{overview.org_name}</p>
        </div>
        <nav>
          {NAV.map((g) => (
            <div className="nav-group" key={g.group}>
              <div className="nav-label">{g.group}</div>
              {g.items.map(([id, label]) => (
                <button key={id} className="nav-btn" aria-current={page === id ? "page" : undefined} onClick={() => setPage(id)}>
                  {label}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="side-foot">
          本页全部主体、件数、金额、案件编号均为模拟。<br />
          截至日 {overview.as_of}
        </div>
      </aside>
      <div className="main">
        <header className="top">
          <div>
            <h2>{TITLES[page][0]}</h2>
            <p className="sub">{TITLES[page][1]}</p>
          </div>
          {analysis ? (
            <div className="filters">
              <label className="field"><span>主体</span>
                <select value={entity} onChange={(e) => setEntity(e.target.value)}>
                  <option>全部主体</option>
                  {entities.map((e) => <option key={e.id}>{e.short}</option>)}
                </select>
              </label>
              <label className="field"><span>年度</span>
                <select value={year} onChange={(e) => setYear(e.target.value)}>
                  {["2026", "2027", "2028", "2029"].map((y) => <option key={y}>{y}</option>)}
                </select>
              </label>
              <div className="field"><span>季度</span>
                <div className="qset">
                  {[1, 2, 3, 4].map((n) => (
                    <label key={n}>
                      <input
                        type="checkbox"
                        checked={quarters.includes(n)}
                        onChange={() => {
                          const next = quarters.includes(n) ? quarters.filter((q) => q !== n) : [...quarters, n].sort();
                          if (next.length) setQuarters(next);
                        }}
                      /> Q{n}
                    </label>
                  ))}
                </div>
              </div>
            </div>
          ) : <div className="tiny">作业页不受季度筛选影响</div>}
        </header>
        <div className="content">
          {error ? <p className="banner">{error}</p> : null}
          {notice ? <p className="msg">{notice}</p> : null}
          {page === "home" && (
            <>
              <div className="banner">模拟数据：组织、主体、件数和金额均为虚构，用于确认界面，不对应任何真实台账。</div>
              <section className="hero">
                <article className="card">
                  <h3>{year} 年费用预测</h3>
                  <div className="big">{wan(overview.forecast_wan)} <span style={{ fontSize: 16, fontWeight: 500 }}>万元</span></div>
                  <p className="tiny">已发生 {wan(overview.occurred_wan)} 万 · 待发生 {wan(overview.pending_wan)} 万 · 口径为全年已发生 + 待发生</p>
                  <button type="button" className="stack-hit" onClick={() => openDrill("forecast:全年", "费用预测 · 全年")}>
                    <i style={{ width: `${occurredPct}%`, background: "#1f6aa5" }} />
                    <i style={{ width: `${100 - occurredPct}%`, background: "#9bb8cc" }} />
                  </button>
                  <div className="legend">
                    <button type="button" onClick={() => openDrill("forecast:已发生", "费用预测 · 已发生")}><i className="dot" style={{ background: "#1f6aa5" }} />已发生</button>
                    <button type="button" onClick={() => openDrill("forecast:待发生", "费用预测 · 待发生")}><i className="dot" style={{ background: "#9bb8cc" }} />待发生</button>
                  </div>
                </article>
                <article className="card">
                  <h3>预算执行</h3>
                  <div className="big">{overview.execution == null ? "—" : `${overview.execution}%`}</div>
                  <p className="tiny">预算 {wan(overview.budget_wan)} 万 · 全年预测 {wan(overview.forecast_wan)} 万</p>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.min(overview.execution || 0, 100)}%` }} /></div>
                  <div className="link"><button className="btn" onClick={() => setPage("budget")}>查看预算执行</button></div>
                </article>
                <article className="card">
                  <h3>还可以用</h3>
                  <div className="big remain-ok">{wan(overview.remain_wan)} <span style={{ fontSize: 16, fontWeight: 500 }}>万元</span></div>
                  <p className="tiny">预算 {wan(overview.budget_wan)} − 全年预测 {wan(overview.forecast_wan)} · 预测口径剩余额度</p>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${overview.budget_wan ? Math.max(0, overview.remain_wan / overview.budget_wan * 100) : 0}%`, background: "#3d8b7a" }} /></div>
                  <p className="hero-note">截至日账面还可动用 {wan(overview.cash_remain_wan)} 万，即预算减去已发生。</p>
                  <div className="link"><button className="btn" onClick={() => openDrill("remain:pending", "预算剩余对应待发生案件")}>查看待发生案件</button></div>
                </article>
              </section>
              <section className="grid-4">
                <Kpi label="在册专利" value={`${overview.case_count.toLocaleString("en-US")} 件`} meta={`发明 ${overview.types["发明"] || 0} · 实用新型 ${overview.types["实用新型"] || 0} · 外观 ${overview.types["外观设计"] || 0}`} onClick={() => setPage("portfolio")} />
                <Kpi label="在审 / 办登" value={`${overview.in_review + overview.grant_pending} 件`} meta={`在审 ${overview.in_review} · 办登 ${overview.grant_pending}`} onClick={() => setPage("status")} />
                <Kpi label="年费阶段" value={`${overview.maintain + overview.maintain_stop} 件`} meta={`维持 ${overview.maintain} · 维持待终止 ${overview.maintain_stop}`} onClick={() => setPage("maintain")} />
                <Kpi label="下期应缴" value={`${wan(overview.next_due_wan)} 万元`} meta={`${year} Q4 维持官费，含待发生`} onClick={() => setPage("maintain")} />
              </section>
              <section className="grid-2 section-gap">
                <article className="card"><h3>类型构成</h3><PieChart slices={typeSlices} centerValue={overview.case_count.toLocaleString("en-US")} centerLabel="在册件数" onPick={(label) => openDrill(`type:${label}`, `类型 · ${label}`)} /></article>
                <article className="card"><h3>费用构成（{year} 预测）</h3><PieChart slices={feeSlices} centerValue={wan(overview.forecast_wan)} centerLabel="万元" onPick={(label) => openDrill(`fee:${label}`, `费用构成 · ${label}`)} /></article>
              </section>
              <section className="grid-2 section-gap">
                <article className="card"><h3>主体分布</h3><HBars rows={Object.entries(overview.entities)} onPick={(label) => openDrill(`entity:${label}`, `主体 · ${label}`)} /></article>
                <article className="card"><h3>阶段结构</h3><HBars rows={STAGE_ORDER.map((s) => [s, overview.stages[s] || 0])} onPick={(label) => openDrill(`stage:${label}`, `阶段 · ${label}`)} /></article>
              </section>
              <section className="grid-2 section-gap">
                <article className="card">
                  <h3>申请趋势（件）</h3>
                  <ColChart rows={overview.trend.map((t) => ({ label: String(t.year), value: t.count }))} unit="件" onPick={(label) => openDrill(`trend:${label}`, `申请年 · ${label}`)} />
                </article>
                <article className="card">
                  <h3>费用构成明细（万元）</h3>
                  <table>
                    <thead><tr><th>项目</th><th className="num">金额</th><th className="num">占比</th><th></th></tr></thead>
                    <tbody>
                      {feeSlices.map((s) => (
                        <tr className="clickable" key={s.label} onClick={() => openDrill(`fee:${s.label}`, `费用构成 · ${s.label}`)}>
                          <td>{s.label}</td>
                          <td className="num">{wan(s.value)}</td>
                          <td className="num">{overview.forecast_wan ? `${((s.value / overview.forecast_wan) * 100).toFixed(1)}%` : "—"}</td>
                          <td>明细</td>
                        </tr>
                      ))}
                      <tr><td>合计</td><td className="num">{wan(overview.forecast_wan)}</td><td className="num">100%</td><td></td></tr>
                    </tbody>
                  </table>
                </article>
              </section>
            </>
          )}

          {page === "portfolio" && (
            <>
              <section className="grid-4">
                <Kpi label="在册合计" value={`${overview.case_count} 件`} meta="当前模拟台账" />
                <Kpi label="发明" value={`${overview.types["发明"] || 0} 件`} meta="" />
                <Kpi label="实用新型" value={`${overview.types["实用新型"] || 0} 件`} meta="" />
                <Kpi label="外观设计" value={`${overview.types["外观设计"] || 0} 件`} meta="" />
              </section>
              <section className="grid-2 section-gap">
                <article className="card"><h3>类型构成</h3><PieChart slices={typeSlices} centerValue={String(overview.case_count)} centerLabel="在册件数" onPick={(label) => openDrill(`type:${label}`, `类型 · ${label}`)} /></article>
                <article className="card"><h3>申请年趋势</h3><ColChart rows={overview.trend.map((t) => ({ label: String(t.year), value: t.count }))} unit="件" onPick={(label) => openDrill(`trend:${label}`, `申请年 · ${label}`)} /></article>
              </section>
              <article className="card section-gap">
                <h3>按主体</h3>
                <table>
                  <thead><tr><th>主体</th><th className="num">发明</th><th className="num">实用新型</th><th className="num">外观</th><th className="num">合计</th><th></th></tr></thead>
                  <tbody>
                    {overview.by_entity.map((e) => (
                      <tr className="clickable" key={e.id} onClick={() => openDrill(`entity:${e.short}`, `主体 · ${e.short}`)}>
                        <td>{e.name}</td><td className="num">{e.inv}</td><td className="num">{e.um}</td><td className="num">{e.des}</td><td className="num">{e.cases}</td><td>明细</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "status" && (
            <>
              <section className="grid-4">
                <Kpi label="申报前" value={`${overview.draft} 件`} meta="撰写中" />
                <Kpi label="在审" value={`${overview.in_review} 件`} meta="已递交至驳回" />
                <Kpi label="办登" value={`${overview.grant_pending} 件`} meta="待缴授予当年年费" />
                <Kpi label="已停止" value={`${(overview.stages["届满"] || 0) + (overview.stages["其他停止"] || 0)} 件`} meta="届满及其他停止" />
              </section>
              <section className="grid-2 section-gap">
                <article className="card"><h3>阶段漏斗</h3><HBars rows={STAGE_ORDER.map((s) => [s, overview.stages[s] || 0])} onPick={(label) => openDrill(`stage:${label}`, `阶段 · ${label}`)} /></article>
                <article className="card">
                  <h3>案件状态</h3>
                  <table>
                    <thead><tr><th>状态</th><th className="num">件数</th><th></th></tr></thead>
                    <tbody>
                      {Object.entries(overview.statuses).map(([s, n]) => (
                        <tr className="clickable" key={s} onClick={() => openDrill(`status:${s}`, `状态 · ${s}`)}><td>{s}</td><td className="num">{n}</td><td>明细</td></tr>
                      ))}
                    </tbody>
                  </table>
                </article>
              </section>
            </>
          )}

          {page === "maintain" && (
            <>
              <section className="grid-4">
                <Kpi label="维持" value={`${overview.maintain} 件`} meta="逐年缴纳年费" />
                <Kpi label="维持待终止" value={`${overview.maintain_stop} 件`} meta="下一年度起不缴" />
                <Kpi label="年费评估放弃" value={`${overview.abandon} 件`} meta="仅保留当前年度未缴" />
                <Kpi label="届满" value={`${overview.expired} 件`} meta="不再计年费" />
              </section>
              <article className="card section-gap">
                <h3>{year} 年维持节奏</h3>
                <GroupColChart
                  rows={overview.maintain_quarters.map((r) => ({ label: `Q${r.quarter}`, occurred: r.occurred, pending: r.pending }))}
                  series={[{ key: "occurred", label: "已发生（笔）", color: "#1f6aa5" }, { key: "pending", label: "待发生（笔）", color: "#9bb8cc" }]}
                  unit="笔"
                  onPick={(label) => openDrill(`maintq:${label}`, `维持季度 · ${year} ${label}`)}
                />
                <table className="section-gap">
                  <thead><tr><th>季度</th><th className="num">已发生（笔）</th><th className="num">待发生（笔）</th><th className="num">官费（万元）</th><th></th></tr></thead>
                  <tbody>
                    {overview.maintain_quarters.map((r) => (
                      <tr className="clickable" key={r.quarter} onClick={() => openDrill(`maintq:Q${r.quarter}`, `维持季度 · ${year} Q${r.quarter}`)}>
                        <td>Q{r.quarter}</td><td className="num">{r.occurred}</td><td className="num">{r.pending}</td><td className="num">{wan(r.official / 10000)}</td><td>明细</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </article>
              <article className="card section-gap">
                <h3>下期应缴摘要</h3>
                <table>
                  <thead><tr><th>窗口</th><th className="num">笔数</th><th className="num">官费（万元）</th><th>说明</th></tr></thead>
                  <tbody>
                    <tr className="clickable" onClick={() => openDrill("maintq:Q4", `维持季度 · ${year} Q4`)}><td>{year} Q4 待缴</td><td className="num">{overview.next_due_count}</td><td className="num">{wan(overview.next_due_wan)}</td><td>本季批次</td></tr>
                    <tr><td>其中办登</td><td className="num">{overview.grant_q4_count}</td><td className="num">{wan(overview.grant_q4_wan)}</td><td>通知日后偏移缴费</td></tr>
                    <tr><td>{Number(year) + 1} Q1 预告</td><td className="num">{overview.next_q1_count}</td><td className="num">{wan(overview.next_q1_wan)}</td><td>含次年 1–3 月周年</td></tr>
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "cases" && (
            <>
              <div className="toolbar">
                <input type="text" placeholder="搜索案件编号或申请号" value={query} onChange={(e) => setQuery(e.target.value)} onBlur={() => reload()} />
                <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}><option>全部类型</option><option>发明</option><option>实用新型</option><option>外观设计</option></select>
                <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}><option>全部状态</option><option>维持</option><option>办登</option><option>实审</option></select>
                <button className="btn" onClick={() => download("")}>导出当前列表</button>
              </div>
              <article className="card">
                <CaseTable rows={cases.slice((casePage - 1) * 50, casePage * 50)} onPick={openCase} showQuarter />
                <div className="toolbar section-gap">
                  <span className="tiny">共 {cases.length} 条，每页 50 条。</span>
                  <button className="btn" disabled={casePage <= 1} onClick={() => setCasePage(casePage - 1)}>上一页</button>
                  <span className="tiny">{casePage} / {Math.max(1, Math.ceil(cases.length / 50))}</span>
                  <button className="btn" disabled={casePage >= Math.ceil(cases.length / 50)} onClick={() => setCasePage(casePage + 1)}>下一页</button>
                </div>
              </article>
            </>
          )}

          {page === "fees" && (
            <>
              <section className="grid-4">
                <Kpi label="全年预测" value={`${wan(overview.forecast_wan)} 万`} meta={`已发生 ${wan(overview.occurred_wan)} · 待发生 ${wan(overview.pending_wan)}`} />
                <Kpi label="申请费预测" value={`${wan(overview.apply_official_wan + overview.apply_agency_wan)} 万`} meta={`官费 ${wan(overview.apply_official_wan)} · 代理费 ${wan(overview.apply_agency_wan)}`} />
                <Kpi label="维持费预测" value={`${wan(overview.maint_official_wan + overview.maint_service_wan)} 万`} meta={`官费 ${wan(overview.maint_official_wan)} · 服务费 ${wan(overview.maint_service_wan)}`} />
                <Kpi label="费减节省" value={`${wan(overview.saved_wan)} 万`} meta="按当前模拟费减标记" />
              </section>
              <section className="grid-2 section-gap">
                <article className="card"><h3>费用构成</h3><PieChart slices={feeSlices} centerValue={wan(overview.forecast_wan)} centerLabel="万元" onPick={(label) => openDrill(`fee:${label}`, `费用构成 · ${label}`)} /></article>
                <article className="card">
                  <h3>分季费用（万元）</h3>
                  <GroupColChart
                    rows={overview.apply_quarters.map((r, i) => ({ label: `Q${r.quarter}`, apply: (r.official + r.agency) / 10000, maint: overview.maintain_quarters[i].official / 10000 }))}
                    series={[{ key: "apply", label: "申请预测", color: "#1f6aa5" }, { key: "maint", label: "维持官费", color: "#3d8b7a" }]}
                    unit="万元"
                    onPick={(label) => openDrill(`feeq:${label}`, `费用季度 · ${year} ${label}`)}
                  />
                </article>
              </section>
              <article className="card section-gap">
                <h3>分季费用明细（万元）</h3>
                <table>
                  <thead><tr><th>季度</th><th className="num">申请实际</th><th className="num">申请预测</th><th className="num">维持官费</th><th className="num">合计预测</th><th></th></tr></thead>
                  <tbody>
                    {overview.apply_quarters.map((r, i) => {
                      const applyActual = (r.actual_official + r.actual_agency) / 10000;
                      const applyPred = (r.official + r.agency) / 10000;
                      const maint = overview.maintain_quarters[i].official / 10000;
                      return (
                        <tr className="clickable" key={r.quarter} onClick={() => openDrill(`feeq:Q${r.quarter}`, `费用季度 · ${year} Q${r.quarter}`)}>
                          <td>{year} Q{r.quarter}</td>
                          <td className="num">{wan(applyActual)}</td>
                          <td className="num">{wan(applyPred)}</td>
                          <td className="num">{wan(maint)}</td>
                          <td className="num">{wan(applyPred + maint)}</td>
                          <td>明细</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </article>
              <article className="card section-gap">
                <h3>按主体费用（{year} 预测，万元）</h3>
                <table>
                  <thead><tr><th>主体</th><th className="num">申请费</th><th className="num">维持费</th><th className="num">合计</th><th></th></tr></thead>
                  <tbody>
                    {overview.by_entity.map((e) => (
                      <tr className="clickable" key={e.id} onClick={() => openDrill(`entity:${e.short}`, `主体 · ${e.short}`)}>
                        <td>{e.short}</td><td className="num">{wan(e.fee_app)}</td><td className="num">{wan(e.fee_maint)}</td><td className="num">{wan(e.forecast)}</td><td>明细</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "apply" && (
            <>
              <section className="grid-2">
                <article className="card">
                  <h3>实际申请</h3>
                  <div className="grid-2">
                    <Kpi label="申请量" value={`${overview.apply_actual_count} 件`} meta="含撰写中" />
                    <Kpi label="官费净额" value={`${wan(overview.apply_actual_official_wan)} 万`} meta="标准口径" />
                    <Kpi label="代理费" value={`${wan(overview.apply_actual_agency_wan)} 万`} meta="按本组织模拟价目" />
                    <Kpi label="费减节省" value={`${wan(overview.apply_actual_saved_wan)} 万`} meta="按当前模拟费减标记" />
                  </div>
                </article>
                <article className="card">
                  <h3>预测申请</h3>
                  <div className="grid-2">
                    <Kpi label="申请量" value={`${overview.apply_actual_count + overview.apply_plan_count} 件`} meta={`实际 + 计划 ${overview.apply_plan_count}`} />
                    <Kpi label="官费净额" value={`${wan(overview.apply_official_wan)} 万`} meta="计划未填季度为 0" />
                    <Kpi label="代理费" value={`${wan(overview.apply_agency_wan)} 万`} meta="计划新案按均值" />
                    <Kpi label="费减节省" value={`${wan(overview.saved_wan)} 万`} meta="计划费减按主体选择" />
                  </div>
                </article>
              </section>
              <article className="card section-gap">
                <h3>季度申请量</h3>
                <GroupColChart
                  rows={overview.apply_quarters.map((r) => ({ label: `Q${r.quarter}`, actual: r.actual, pred: r.forecast }))}
                  series={[{ key: "actual", label: "实际", color: "#9bb8cc" }, { key: "pred", label: "预测（实际+计划）", color: "#1f6aa5" }]}
                  unit="件"
                  onPick={(label) => openDrill(`applyq:${label}`, `申请季度 · ${year} ${label}`)}
                />
                <table className="section-gap">
                  <thead><tr><th>季度</th><th className="num">实际（件）</th><th className="num">计划（件）</th><th className="num">预测（件）</th><th></th></tr></thead>
                  <tbody>
                    {overview.apply_quarters.map((r) => (
                      <tr className="clickable" key={r.quarter} onClick={() => openDrill(`applyq:Q${r.quarter}`, `申请季度 · ${year} Q${r.quarter}`)}>
                        <td>Q{r.quarter}</td><td className="num">{r.actual}</td><td className="num">{r.plan}</td><td className="num">{r.forecast}</td><td>明细</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "annuity" && (
            <>
              <section className="grid-4">
                <Kpi label="维持官费" value={`${wan(overview.maint_official_wan)} 万`} meta={`常规 ${wan(overview.maint_regular_wan)} · 办登 ${wan(overview.maint_grant_wan)}`} />
                <Kpi label="服务费" value={`${wan(overview.maint_service_wan)} 万`} meta={`${overview.fees.service} 元 / 件 / 次`} />
                <Kpi label="已发生官费" value={`${wan(overview.maint_occurred_official_wan)} 万`} meta="截至日前" />
                <Kpi label="待发生官费" value={`${wan(overview.maint_pending_official_wan)} 万`} meta="截至日后" />
              </section>
              <article className="card section-gap">
                <h3>季度维持费</h3>
                <ColChart rows={overview.maintain_quarters.map((r) => ({ label: `Q${r.quarter}`, value: Number((r.official / 10000).toFixed(1)), display: (r.official / 10000).toFixed(1) }))} unit="万元" onPick={(label) => openDrill(`maintq:${label}`, `维持季度 · ${year} ${label}`)} />
                <table className="section-gap">
                  <thead><tr><th>季度</th><th className="num">常规官费（万）</th><th className="num">办登官费（万）</th><th className="num">服务费（万）</th><th className="num">笔数</th><th></th></tr></thead>
                  <tbody>
                    {overview.maintain_quarters.map((r) => (
                      <tr className="clickable" key={r.quarter} onClick={() => openDrill(`maintq:Q${r.quarter}`, `维持季度 · ${year} Q${r.quarter}`)}>
                        <td>Q{r.quarter}</td>
                        <td className="num">{wan(r.regular / 10000)}</td>
                        <td className="num">{wan(r.grant / 10000)}</td>
                        <td className="num">{wan(r.service / 10000)}</td>
                        <td className="num">{r.count}</td>
                        <td>明细</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </article>
              <article className="card section-gap">
                <h3>专利年段（常规官费）</h3>
                <table>
                  <thead><tr><th>年段</th><th className="num">发明（笔）</th><th className="num">实用新型（笔）</th><th className="num">外观（笔）</th><th className="num">官费（万）</th></tr></thead>
                  <tbody>
                    {overview.annuity_bands.map((r) => (
                      <tr key={r.band}><td>{r.band}</td><td className="num">{r.inv}</td><td className="num">{r.um}</td><td className="num">{r.des}</td><td className="num">{wan(r.official_wan)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "budget" && (
            <>
              <section className="hero">
                <article className="card">
                  <h3>{year} 年预算执行</h3>
                  <div className="big">{wan(overview.forecast_wan)} / {wan(overview.budget_wan)}</div>
                  <p className="tiny">预测占预算 {overview.execution ?? "—"}%</p>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.min(overview.execution || 0, 100)}%` }} /></div>
                </article>
                <article className="card">
                  <h3>还可以用</h3>
                  <div className="big remain-ok">{wan(overview.remain_wan)} <span style={{ fontSize: 16, fontWeight: 500 }}>万元</span></div>
                  <p className="tiny">预算 {wan(overview.budget_wan)} − 全年预测 {wan(overview.forecast_wan)}</p>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${overview.budget_wan ? Math.max(0, overview.remain_wan / overview.budget_wan * 100) : 0}%`, background: "#3d8b7a" }} /></div>
                  <p className="hero-note">截至日账面还可动用 {wan(overview.cash_remain_wan)} 万。</p>
                  <div className="link"><button className="btn" onClick={() => openDrill("remain:pending", "预算剩余对应待发生案件")}>查看待发生案件</button></div>
                </article>
                <article className="card">
                  <h3>口径</h3>
                  <ul className="note-list">
                    <li>预算在经营调配页按主体 × 年度填写，单位万元。</li>
                    <li>未填预算的主体不参与对比。</li>
                    <li>预测含全部主体，含未归属案件费用。</li>
                  </ul>
                </article>
              </section>
              <article className="card">
                <h3>分主体预算</h3>
                <table>
                  <thead><tr><th>主体</th><th className="num">预算（万）</th><th className="num">预测（万）</th><th className="num">差额（万）</th><th>状态</th></tr></thead>
                  <tbody>
                    {overview.by_entity.filter((e) => !e.locked).map((e) => {
                      const budget = Number(e.budget || 0);
                      const filled = Boolean(e.budget);
                      const gap = budget - e.forecast;
                      return (
                        <tr key={e.id}>
                          <td>{e.short}</td>
                          <td className="num">{filled ? e.budget : "—"}</td>
                          <td className="num">{wan(e.forecast)}</td>
                          <td className="num">{filled ? wan(gap) : "—"}</td>
                          <td>{filled ? <span className={`tag ${gap >= 0 ? "ok" : "bad"}`}>{gap >= 0 ? "结余" : "超出"}</span> : <span className="tag mute">未填预算</span>}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "bills" && (
            <>
              <section className="grid-4">
                <Kpi label="生效账单" value={`${bills.filter((b) => b.status === "生效").length} 批`} meta={`申请 ${bills.filter((b) => String(b.kind).includes("申请")).length} · 维持 ${bills.filter((b) => String(b.kind).includes("维持")).length}`} />
                <Kpi label="账单官费" value={`${wan(bills.reduce((s, b) => s + b.official, 0) / 10000)} 万`} meta="已出账" />
                <Kpi label="预测对照" value={`${wan(((overview.apply_quarters[2]?.actual_official || 0) + (overview.maintain_quarters[2]?.official || 0)) / 10000)} 万`} meta="同所属期 2026 Q3 官费" />
                <Kpi label="差异" value={`${wan((bills.reduce((s, b) => s + b.official, 0) - ((overview.apply_quarters[2]?.actual_official || 0) + (overview.maintain_quarters[2]?.official || 0))) / 10000)} 万`} meta="账单官费减去同期预测" />
              </section>
              <article className="card section-gap">
                <div className="toolbar">
                  <label className="btn">
                    导入账单
                    <input type="file" accept=".xlsx" hidden onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      await uploadBills(file);
                      setNotice("账单已导入。");
                      setBills((await fetchBills()).items);
                    }} />
                  </label>
                </div>
                <table>
                  <thead><tr><th>批次</th><th>类型</th><th>账单号</th><th>所属期</th><th className="num">明细</th><th className="num">官费</th><th className="num">代理/服务费</th><th>匹配</th><th>状态</th></tr></thead>
                  <tbody>
                    {bills.map((b) => (
                      <tr key={b.id}><td>{b.id}</td><td>{b.kind}</td><td>{b.bill_no}</td><td>{b.period}</td><td className="num">{b.rows}</td><td className="num">{yuan(b.official)}</td><td className="num">{yuan(b.agency)}</td><td>{b.matched}</td><td>{b.status === "生效" ? <span className="tag ok">生效</span> : <span className="tag mute">{b.status}</span>}</td></tr>
                    ))}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "alloc" && alloc && (
            <AllocPage
              alloc={alloc}
              planEntity={planEntity}
              setPlanEntity={setPlanEntity}
              onReload={async () => { setAlloc(await fetchAlloc()); await reload(); }}
              setNotice={setNotice}
            />
          )}

          {page === "ingest" && (
            <>
              <div className="banner">第一期字段映射使用配置文件。页面提供导入、校验和批次，映射编辑界面后续再做。</div>
              <section className="grid-2">
                <article className="card">
                  <h3>导入台账</h3>
                  <div className="upload">
                    <strong>选择 xlsx 台账文件</strong>
                    <p className="tiny">列名按 config/mapping.json。案件编号覆盖，未出现的案件保留。</p>
                    <input type="file" accept=".xlsx" onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      await uploadLedger(file);
                      setNotice("台账已导入。");
                      await reload();
                      setImports((await fetchImports()).items);
                    }} />
                  </div>
                </article>
                <article className="card">
                  <h3>当前库</h3>
                  <Kpi label="当前案件" value={`${overview.case_count} 件`} meta={imports[0] ? `最近一批接收 ${imports[0].accepted} 行` : "尚无导入批次"} />
                </article>
              </section>
              <article className="card section-gap">
                <h3>当前映射</h3>
                <table>
                  <thead><tr><th>标准字段</th><th>台账列名</th></tr></thead>
                  <tbody>
                    {Object.entries(mapping).filter(([key]) => key !== "entity_prefix").map(([key, value]) => (
                      <tr key={key}><td>{key}</td><td>{String(value)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </article>
              <article className="card section-gap">
                <h3>最近一批校验</h3>
                <table>
                  <thead><tr><th>行</th><th>案件编号</th><th>问题</th><th>处理</th></tr></thead>
                  <tbody>
                    {(imports[0]?.issues || []).length ? (imports[0].issues as any[]).map((issue, idx) => (
                      <tr key={idx}><td>{issue.row}</td><td>{issue.case_no || "—"}</td><td>{issue.problem}</td><td><span className="tag bad">拒收该行</span></td></tr>
                    )) : <tr><td colSpan={4}>最近一批没有拒收行。</td></tr>}
                  </tbody>
                </table>
              </article>
              <article className="card section-gap">
                <h3>导入批次</h3>
                <table>
                  <thead><tr><th>批次</th><th>文件</th><th>接收</th><th>截至日</th></tr></thead>
                  <tbody>
                    {imports.map((row) => <tr key={row.id}><td>{row.id}</td><td>{row.source_name}</td><td>{row.accepted} / {row.row_count}</td><td>{row.as_of}</td></tr>)}
                  </tbody>
                </table>
              </article>
            </>
          )}

          {page === "rules" && alloc && (
            <RulesPage alloc={alloc} onSaved={async () => { setNotice("规则已保存。"); setAlloc(await fetchAlloc()); await reload(); }} />
          )}
        </div>
      </div>

      {(drill || detail) && (
        <div className="drawer-mask open" onClick={(e) => { if (e.target === e.currentTarget) { setDrill(null); setDetail(null); } }}>
          <aside className={`drawer ${drill && !detail ? "wide" : ""}`} role="dialog" aria-modal="true">
            {detail ? (
              <>
                <div className="toolbar" style={{ justifyContent: "space-between" }}>
                  <h3>{detail.case_no}</h3>
                  <button className="btn" onClick={() => setDetail(null)}>关闭</button>
                </div>
                <p className="tiny">{detail.patent_type} · {detail.status} · {detail.entity}</p>
                <dl className="props">
                  <dt>申请号</dt><dd>{detail.app_no || "—"}</dd>
                  <dt>申请日</dt><dd>{detail.filing_date || "—"}</dd>
                  <dt>费减</dt><dd>{detail.reduction_rule}</dd>
                  <dt>当前年度</dt><dd>{detail.current_year || "—"}</dd>
                  <dt>下次应缴</dt><dd>{detail.next_due || "—"}</dd>
                  <dt>预计金额</dt><dd>{detail.next_amount ? `${yuan(detail.next_amount)} 元` : "—"}</dd>
                </dl>
                <h3>维持官费时间线</h3>
                <table>
                  <thead><tr><th>年度</th><th>应缴</th><th className="num">官费</th><th>状态</th></tr></thead>
                  <tbody>
                    {(detail.timeline || []).slice(0, 8).map((line) => (
                      <tr key={`${line.year}-${line.patent_year}`}><td>{line.year}</td><td>{line.due}</td><td className="num">{yuan(line.official)}</td><td>{line.occurred ? "已发生" : "待发生"}</td></tr>
                    ))}
                  </tbody>
                </table>
              </>
            ) : drill ? (
              <>
                <div className="toolbar" style={{ justifyContent: "space-between" }}>
                  <h3>{drill.title}</h3>
                  <div className="toolbar" style={{ margin: 0 }}>
                    <button className="btn primary" onClick={() => download(drill.slice)}>导出案件明细</button>
                    <button className="btn" onClick={() => setDrill(null)}>关闭</button>
                  </div>
                </div>
                <p className="tiny">当前口径 {drill.rows.length} 条。导出文件与下列明细一致。</p>
                <CaseTable rows={drill.rows.slice(0, 80)} onPick={openCase} showQuarter />
                {drill.rows.length > 80 ? <p className="tiny">抽屉先展示前 80 条，导出文件包含全部 {drill.rows.length} 条。</p> : null}
              </>
            ) : null}
          </aside>
        </div>
      )}
    </div>
  );
}

function Kpi({ label, value, meta, onClick }: { label: string; value: string; meta: string; onClick?: () => void }) {
  return (
    <article className="card kpi">
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      <div className="meta">{meta}</div>
      {onClick ? <div className="link"><button className="btn ghost" onClick={onClick}>查看明细</button></div> : null}
    </article>
  );
}

function CaseTable({ rows, onPick, showQuarter }: { rows: CaseRow[]; onPick: (id: string) => void; showQuarter?: boolean }) {
  return (
    <table>
      <thead><tr><th>案件编号</th><th>申请号</th><th>类型</th><th>申请日</th><th>状态</th><th>主体</th><th>费减</th><th className="num">当前年度</th><th>下次应缴</th><th className="num">预计金额</th>{showQuarter ? <th>归属季度</th> : null}</tr></thead>
      <tbody>
        {rows.map((c) => (
          <tr className="clickable" key={c.case_no} onClick={() => onPick(c.case_no)}>
            <td>{c.case_no}</td><td>{c.app_no || "—"}</td><td>{c.patent_type}</td><td>{c.filing_date || "—"}</td><td>{c.status}</td><td>{c.entity}</td><td>{c.reduction_rule}</td>
            <td className="num">{c.current_year || "—"}</td><td>{c.next_due || "—"}</td><td className="num">{c.next_amount ? yuan(c.next_amount) : "—"}</td>
            {showQuarter ? <td>{c.quarter || "—"}</td> : null}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function AllocPage({ alloc, planEntity, setPlanEntity, onReload, setNotice }: any) {
  const [org, setOrg] = useState(alloc.org_name);
  const [entities, setEntities] = useState(alloc.entities.filter((e: any) => !e.locked));
  const [budgets, setBudgets] = useState(alloc.budgets);
  const [plans, setPlans] = useState(alloc.plans);
  const [name, setName] = useState("");
  const [short, setShort] = useState("");
  const years = [2026, 2027, 2028, 2029];
  const types = ["发明", "实用新型", "外观设计"];

  function budgetOf(shortName: string, year: number) {
    return budgets.find((b: any) => b.entity_short === shortName && b.year === year)?.amount_wan || "";
  }
  function planOf(shortName: string, type: string, quarter: number) {
    return plans.find((p: any) => p.entity_short === shortName && p.year === 2026 && p.quarter === quarter && p.patent_type === type)?.qty || 0;
  }

  return (
    <>
      <div className="toolbar" style={{ justifyContent: "space-between" }}>
        <p className="tiny" style={{ margin: 0 }}>组织、主体、预算、预测件数在本页一次保存。主体可增加或删除。</p>
        <button className="btn primary" onClick={async () => {
          await saveAlloc({ org_name: org, entities, budgets, plans });
          setNotice("调配已保存。");
          await onReload();
        }}>保存调配</button>
      </div>
      <article className="card">
        <h3>组织</h3>
        <label className="field"><span>组织名称</span><input type="text" value={org} onChange={(e) => setOrg(e.target.value)} /></label>
      </article>
      <article className="card section-gap">
        <h3>主体</h3>
        <table>
          <thead><tr><th>主体全称</th><th>简称</th><th>计划费减</th><th></th></tr></thead>
          <tbody>
            {entities.map((e: any, idx: number) => (
              <tr key={e.id}>
                <td><input type="text" value={e.name} onChange={(ev) => setEntities(entities.map((x: any, i: number) => i === idx ? { ...x, name: ev.target.value } : x))} /></td>
                <td><input type="text" value={e.short} onChange={(ev) => setEntities(entities.map((x: any, i: number) => i === idx ? { ...x, short: ev.target.value } : x))} /></td>
                <td>
                  <select value={e.reduction} onChange={(ev) => setEntities(entities.map((x: any, i: number) => i === idx ? { ...x, reduction: ev.target.value } : x))}>
                    <option>不减缓</option><option>减缓85%</option><option>减缓70%</option>
                  </select>
                </td>
                <td><button className="btn danger" onClick={async () => {
                  if (!window.confirm(`删除主体「${e.short}」？相关模拟案件将归入未归属。`)) return;
                  await deleteEntity(e.id);
                  await onReload();
                  setEntities((await fetchAlloc()).entities.filter((x: any) => !x.locked));
                }}>删除</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="add-grid">
          <label className="field"><span>新增主体全称</span><input type="text" value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="field"><span>简称</span><input type="text" value={short} onChange={(e) => setShort(e.target.value)} /></label>
          <label className="field"><span>计划费减</span><select defaultValue="不减缓" id="newRed"><option>不减缓</option><option>减缓85%</option><option>减缓70%</option></select></label>
          <button className="btn primary" onClick={async () => {
            const reduction = (document.getElementById("newRed") as HTMLSelectElement).value;
            await addEntity({ name, short, reduction });
            setName(""); setShort("");
            await onReload();
            setEntities((await fetchAlloc()).entities.filter((x: any) => !x.locked));
          }}>增加主体</button>
        </div>
      </article>
      <article className="card section-gap">
        <h3>年度预算（万元）</h3>
        <table>
          <thead><tr><th>主体</th>{years.map((y) => <th className="num" key={y}>{y}</th>)}</tr></thead>
          <tbody>
            {entities.map((e: any) => (
              <tr key={e.id}>
                <td>{e.short}</td>
                {years.map((y) => (
                  <td className="num" key={y}>
                    <input type="number" value={budgetOf(e.short, y)} onChange={(ev) => {
                      const next = budgets.filter((b: any) => !(b.entity_short === e.short && b.year === y));
                      next.push({ entity_short: e.short, year: y, amount_wan: ev.target.value });
                      setBudgets(next);
                    }} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </article>
      <article className="card section-gap">
        <h3>预测申请件数 · {planEntity} · 2026</h3>
        <select value={planEntity} onChange={(e) => setPlanEntity(e.target.value)}>
          {entities.map((e: any) => <option key={e.id}>{e.short}</option>)}
        </select>
        <table>
          <thead><tr><th>类型</th>{[1, 2, 3, 4].map((q) => <th className="num" key={q}>Q{q}</th>)}</tr></thead>
          <tbody>
            {types.map((type) => (
              <tr key={type}>
                <td>{type}</td>
                {[1, 2, 3, 4].map((q) => (
                  <td className="num" key={q}>
                    <input type="number" value={planOf(planEntity, type, q)} onChange={(ev) => {
                      const next = plans.filter((p: any) => !(p.entity_short === planEntity && p.year === 2026 && p.quarter === q && p.patent_type === type));
                      next.push({ entity_short: planEntity, year: 2026, quarter: q, patent_type: type, qty: Number(ev.target.value || 0) });
                      setPlans(next);
                    }} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </article>
    </>
  );
}

function RulesPage({ alloc, onSaved }: any) {
  const [fees, setFees] = useState(alloc.fees);
  const [offsets, setOffsets] = useState(alloc.offsets);
  const keys = [
    ["agency_发明", "发明代理费"],
    ["agency_实用新型", "实用新型代理费"],
    ["agency_外观设计", "外观代理费"],
    ["design_step", "外观每多一项"],
    ["agency_priority", "优先权代理费"],
    ["service", "年费服务费"]
  ];
  const annuityRows = [
    ["发明", "1–3", "900"], ["发明", "4–6", "1,200"], ["发明", "7–9", "2,000"],
    ["发明", "10–12", "4,000"], ["发明", "13–15", "6,000"], ["发明", "16–20", "8,000"],
    ["实用新型", "1–3", "600"], ["实用新型", "4–5", "900"], ["实用新型", "6–8", "1,200"], ["实用新型", "9–10", "2,000"],
    ["外观设计", "1–3", "600"], ["外观设计", "4–5", "900"], ["外观设计", "6–8", "1,200"], ["外观设计", "9–10", "2,000"],
    ["外观设计（申请日 ≥ 2021-06-01）", "11–15", "3,000"]
  ];
  return (
    <>
      <div className="toolbar" style={{ justifyContent: "flex-end" }}>
        <button className="btn primary" onClick={async () => { await saveRules({ fees, ...offsets }); await onSaved(); }}>保存规则</button>
      </div>
      <section className="grid-2">
        <article className="card">
          <h3>申请官费（元）</h3>
          <table>
            <thead><tr><th>费用项</th><th className="num">发明</th><th className="num">实用新型</th><th className="num">外观</th></tr></thead>
            <tbody>
              <tr><td>申请费</td><td className="num">900</td><td className="num">500</td><td className="num">500</td></tr>
              <tr><td>实质审查费</td><td className="num">2,500</td><td className="num">—</td><td className="num">—</td></tr>
              <tr><td>公布印刷费</td><td className="num">50</td><td className="num">—</td><td className="num">—</td></tr>
              <tr><td>权利要求附加费（第 11 项起）</td><td className="num">150 / 项</td><td className="num">150 / 项</td><td className="num">—</td></tr>
              <tr><td>优先权要求费</td><td className="num">80 / 项</td><td className="num">80 / 项</td><td className="num">80 / 项</td></tr>
            </tbody>
          </table>
          <p className="tiny">申请官费按国内现行标准。</p>
        </article>
        <article className="card">
          <h3>代理价目与服务费（元）</h3>
          <table>
            <thead><tr><th>项目</th><th className="num">本组织模拟价</th></tr></thead>
            <tbody>
              {keys.map(([key, label]) => (
                <tr key={key}><td>{label}</td><td className="num"><input type="number" value={fees[key]} onChange={(e) => setFees({ ...fees, [key]: Number(e.target.value) })} /></td></tr>
              ))}
            </tbody>
          </table>
          <p className="tiny">代理费和服务费为本组织模拟价，可在本页修改。年费和申请官费仍按国内现行标准。</p>
        </article>
      </section>
      <article className="card section-gap">
        <h3>年费阶梯（元 / 年）</h3>
        <table>
          <thead><tr><th>类型</th><th>专利年度</th><th className="num">标准年费</th></tr></thead>
          <tbody>
            {annuityRows.map((row) => (
              <tr key={row.join("-")}><td>{row[0]}</td><td>{row[1]}</td><td className="num">{row[2]}</td></tr>
            ))}
          </tbody>
        </table>
        <p className="tiny">年费按国内现行标准。费减后为标准的 15% 或 30%，只在授权当年起 10 个专利年度内。</p>
      </article>
      <article className="card section-gap">
        <h3>规则与偏移</h3>
        <div className="grid-3">
          <label className="field"><span>办登缴费偏移（天）</span><input type="number" value={offsets.registration_offset_days} onChange={(e) => setOffsets({ ...offsets, registration_offset_days: Number(e.target.value) })} /></label>
          <label className="field"><span>办登年度偏移（天）</span><input type="number" value={offsets.registration_year_offset_days} onChange={(e) => setOffsets({ ...offsets, registration_year_offset_days: Number(e.target.value) })} /></label>
          <label className="field"><span>提前缴费量（天）</span><input type="number" value={offsets.early_buffer_days} onChange={(e) => setOffsets({ ...offsets, early_buffer_days: Number(e.target.value) })} /></label>
        </div>
        <ul className="note-list section-gap">
          <li>已缴判断：已缴费年度达到该年，或周年日不晚于截至日。</li>
          <li>放弃：只保留当前专利年度尚未缴纳的年费。</li>
          <li>维持待终止：当前年度仍按已缴规则，下一年度起不缴。</li>
          <li>截至日取最近一次导入日，页面不手填。</li>
        </ul>
      </article>
    </>
  );
}
