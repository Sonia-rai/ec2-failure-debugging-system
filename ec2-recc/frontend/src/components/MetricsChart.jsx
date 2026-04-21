import {
  LineChart, Line, AreaChart, Area, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts'

const CHART_CONFIG = {
  cpuutilization:     { label: 'CPU Utilization',      unit: '%',   color: '#6366f1', warn: 80, crit: 95 },
  mem_used_percent:   { label: 'Memory Used',          unit: '%',   color: '#8b5cf6', warn: 85, crit: 95 },
  disk_used_percent:  { label: 'Disk Used',            unit: '%',   color: '#f97316', warn: 80, crit: 90 },
  networkin:          { label: 'Network In',           unit: ' B',  color: '#14b8a6' },
  networkout:         { label: 'Network Out',          unit: ' B',  color: '#3b82f6' },
  statuscheckfailed:  { label: 'Status Check Failed',  unit: '',    color: '#ef4444' },
  diskreadbytes:      { label: 'Disk Read',            unit: ' B',  color: '#22c55e' },
  diskwritebytes:     { label: 'Disk Write',           unit: ' B',  color: '#eab308' },
  cpu_usage_user:     { label: 'CPU User %',           unit: '%',   color: '#60a5fa' },
  cpu_usage_system:   { label: 'CPU System %',         unit: '%',   color: '#a78bfa' },
}

function formatTs(ts) {
  try {
    return new Date(ts).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', hour12: false })
  } catch { return ts }
}

function formatVal(v, unit) {
  if (Math.abs(v) > 1_000_000) return `${(v / 1_000_000).toFixed(1)}M${unit}`
  if (Math.abs(v) > 1_000)     return `${(v / 1_000).toFixed(1)}K${unit}`
  return `${v?.toFixed?.(1) ?? v}${unit}`
}

const CustomTooltip = ({ active, payload, label, unit }) => {
  if (!active || !payload?.length) return null
  return (
    <div style={{
      background: 'rgba(6,13,31,0.95)', border: '1px solid rgba(255,255,255,0.12)',
      borderRadius: 8, padding: '8px 12px', fontSize: 12,
    }}>
      <div style={{ color: 'var(--txt-muted)', marginBottom: 4 }}>
        {formatTs(label)}
      </div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color }}>
          {formatVal(p.value, unit)}
        </div>
      ))}
    </div>
  )
}

function MetricChart({ metricKey, data }) {
  const cfg = CHART_CONFIG[metricKey] || { label: metricKey, unit: '', color: '#6366f1' }
  const points = (data?.datapoints || []).map(dp => ({
    ts: dp.timestamp,
    value: dp.value,
  }))
  const stats = data?.stats || {}

  if (points.length === 0) {
    return (
      <div className="chart-card">
        <div className="chart-title">{cfg.label}</div>
        <div className="no-metric">
          <div className="no-metric-icon">📭</div>
          <div>No data in selected time range</div>
        </div>
      </div>
    )
  }

  return (
    <div className="chart-card">
      <div className="chart-header">
        <div className="chart-title">
          <span style={{ color: cfg.color }}>●</span> {cfg.label}
        </div>
        <div className="chart-stats">
          <div className="chart-stat-item">
            <span className="chart-stat-val">{formatVal(stats.max || 0, cfg.unit)}</span>
            <span className="chart-stat-lbl">Peak</span>
          </div>
          <div className="chart-stat-item">
            <span className="chart-stat-val">{formatVal(stats.avg || 0, cfg.unit)}</span>
            <span className="chart-stat-lbl">Avg</span>
          </div>
          <div className="chart-stat-item">
            <span className="chart-stat-val">{formatVal(stats.latest || 0, cfg.unit)}</span>
            <span className="chart-stat-lbl">Latest</span>
          </div>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={160}>
        <AreaChart data={points} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id={`grad-${metricKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={cfg.color} stopOpacity={0.3} />
              <stop offset="100%" stopColor={cfg.color} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis
            dataKey="ts" tickFormatter={formatTs}
            tick={{ fontSize: 10, fill: 'var(--txt-muted)' }} axisLine={false} tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fontSize: 10, fill: 'var(--txt-muted)' }} axisLine={false} tickLine={false}
            tickFormatter={v => formatVal(v, cfg.unit)}
          />
          <Tooltip content={<CustomTooltip unit={cfg.unit} />} />
          {cfg.warn && <ReferenceLine y={cfg.warn} stroke="#eab308" strokeDasharray="4 4" strokeOpacity={0.6} />}
          {cfg.crit && <ReferenceLine y={cfg.crit} stroke="#ef4444" strokeDasharray="4 4" strokeOpacity={0.6} />}
          <Area
            type="monotone" dataKey="value"
            stroke={cfg.color} strokeWidth={2}
            fill={`url(#grad-${metricKey})`}
            dot={false} activeDot={{ r: 4, fill: cfg.color }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function MetricsChart({ metricsSnapshot }) {
  const metrics = metricsSnapshot?.metrics || {}
  const keys = Object.keys(metrics)

  if (keys.length === 0) {
    return (
      <div className="card" style={{ textAlign: 'center', padding: 40 }}>
        <div style={{ fontSize: 40, marginBottom: 12 }}>📊</div>
        <div style={{ color: 'var(--txt-muted)' }}>
          No CloudWatch metrics available for this instance.
          <br />
          <span style={{ fontSize: 12 }}>Install the CloudWatch Agent to get memory &amp; disk metrics.</span>
        </div>
      </div>
    )
  }

  const alerts = metricsSnapshot?.summary?.alerts || []

  return (
    <div className="fade-up">
      {alerts.length > 0 && (
        <div style={{ marginBottom: 20, display: 'flex', flexDirection: 'column', gap: 8 }}>
          {alerts.map((a, i) => (
            <div key={i} style={{
              padding: '10px 16px', borderRadius: 8,
              background: a.startsWith('CRITICAL') ? 'rgba(239,68,68,0.1)' : 'rgba(234,179,8,0.09)',
              border: `1px solid ${a.startsWith('CRITICAL') ? 'rgba(239,68,68,0.3)' : 'rgba(234,179,8,0.3)'}`,
              fontSize: 13, color: a.startsWith('CRITICAL') ? 'var(--sev-critical)' : 'var(--sev-medium)',
              display: 'flex', alignItems: 'center', gap: 8,
            }}>
              {a.startsWith('CRITICAL') ? '🔴' : '🟡'} {a}
            </div>
          ))}
        </div>
      )}
      <div className="metrics-grid">
        {keys.map(k => <MetricChart key={k} metricKey={k} data={metrics[k]} />)}
      </div>
    </div>
  )
}
