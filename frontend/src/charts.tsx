const PIE_COLORS = ["#1f6aa5", "#3d8b7a", "#c4a574", "#5b6b7c", "#9bb8cc"];

export function PieChart({
  slices,
  centerValue,
  centerLabel,
  onPick
}: {
  slices: { label: string; value: number; display?: string; pct?: string }[];
  centerValue: string;
  centerLabel: string;
  onPick: (label: string) => void;
}) {
  const total = slices.reduce((s, x) => s + x.value, 0) || 1;
  const cx = 88, cy = 88, r = 72, ir = 44;
  let a0 = -Math.PI / 2;
  const arcs = slices.map((s, i) => {
    const sweep = (s.value / total) * Math.PI * 2;
    const a1 = a0 + sweep;
    const large = sweep > Math.PI ? 1 : 0;
    const pt = (ang: number, rad: number) => [cx + rad * Math.cos(ang), cy + rad * Math.sin(ang)];
    const [x0, y0] = pt(a0, r);
    const [x1, y1] = pt(a1, r);
    const [x2, y2] = pt(a1, ir);
    const [x3, y3] = pt(a0, ir);
    a0 = a1;
    return { ...s, d: `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1} L ${x2} ${y2} A ${ir} ${ir} 0 ${large} 0 ${x3} ${y3} Z`, color: PIE_COLORS[i % PIE_COLORS.length] };
  });
  return (
    <>
      <div className="chart-wrap">
        <svg className="pie-svg" viewBox="0 0 176 176" role="img" aria-label={centerLabel}>
          {arcs.map((s) => (
            <path key={s.label} className="pie-hit" tabIndex={0} role="button" aria-label={s.label} d={s.d} fill={s.color} onClick={() => onPick(s.label)} />
          ))}
          <text x="88" y="84" textAnchor="middle" fontSize="16" fontWeight="650" fill="#16304a">{centerValue}</text>
          <text x="88" y="102" textAnchor="middle" fontSize="11" fill="#5b6b7c">{centerLabel}</text>
        </svg>
        <div className="legend">
          {slices.map((s, i) => {
            const pct = s.pct || `${((s.value / total) * 100).toFixed(1)}%`;
            return (
              <button type="button" key={s.label} onClick={() => onPick(s.label)}>
                <i className="dot" style={{ background: PIE_COLORS[i % PIE_COLORS.length] }} />
                {s.label} {s.display || s.value} · {pct}
              </button>
            );
          })}
        </div>
      </div>
      <p className="drill-hint">点击扇区或图例查看对应案件明细，并可导出。</p>
    </>
  );
}

export function ColChart({
  rows,
  unit,
  onPick
}: {
  rows: { label: string; value: number; display?: string }[];
  unit: string;
  onPick: (label: string) => void;
}) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <>
      <div className="chart-cols" role="group" aria-label={`柱状趋势图，单位${unit}`}>
        {rows.map((r) => (
          <button type="button" className="chart-col clickable" key={r.label} onClick={() => onPick(r.label)}>
            <div className="val">{r.display || r.value}</div>
            <div className="shaft" style={{ height: Math.max(6, (r.value / max) * 148) }} />
            <div className="lab">{r.label}</div>
          </button>
        ))}
      </div>
      <p className="axis-note">纵轴：{unit}。点击柱子查看对应案件明细，并可导出。</p>
    </>
  );
}

export function GroupColChart({
  rows,
  series,
  unit,
  onPick
}: {
  rows: Record<string, string | number>[];
  series: { key: string; label: string; color: string }[];
  unit: string;
  onPick: (label: string) => void;
}) {
  const max = Math.max(...rows.flatMap((r) => series.map((s) => Number(r[s.key] || 0))), 1);
  return (
    <>
      <div className="chart-cols" role="group" aria-label={`分组柱状图，单位${unit}`}>
        {rows.map((r) => (
          <button type="button" className="chart-col clickable" key={String(r.label)} onClick={() => onPick(String(r.label))}>
            <div className="pair">
              {series.map((s) => (
                <i key={s.key} title={`${s.label} ${r[s.key]}`} style={{ height: Math.max(6, (Number(r[s.key] || 0) / max) * 140), background: s.color }} />
              ))}
            </div>
            <div className="lab">{String(r.label)}</div>
          </button>
        ))}
      </div>
      <div className="legend">
        {series.map((s) => (
          <span key={s.key}><i className="dot" style={{ background: s.color }} />{s.label}</span>
        ))}
      </div>
      <p className="axis-note">纵轴：{unit}。点击季度柱组查看对应案件明细，并可导出。</p>
    </>
  );
}

export function HBars({
  rows,
  onPick
}: {
  rows: [string, number][];
  onPick: (label: string) => void;
}) {
  const max = Math.max(...rows.map((r) => r[1]), 1);
  return (
    <>
      <div className="bars">
        {rows.map(([name, n]) => (
          <button type="button" className="bar-row clickable" key={name} onClick={() => onPick(name)}>
            <div className="name">{name}</div>
            <div className="hbar"><span style={{ width: `${Math.max(4, (n / max) * 100)}%` }} /></div>
            <div className="n">{n.toLocaleString("en-US")}</div>
          </button>
        ))}
      </div>
      <p className="drill-hint">点击条目查看对应案件明细，并可导出。</p>
    </>
  );
}
