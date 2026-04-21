import { useState } from 'react'
import SeverityBadge from './SeverityBadge'
import SkillCard from './SkillCard'
import TimelineView from './TimelineView'
import MetricsChart from './MetricsChart'

const TABS = [
  { id: 'overview',  icon: '📊', label: 'Overview' },
  { id: 'skills',    icon: '🤖', label: 'Skill Results' },
  { id: 'timeline',  icon: '⏱',  label: 'Timeline' },
  { id: 'metrics',   icon: '📈', label: 'Metrics' },
  { id: 'report',    icon: '📄', label: 'Full Report' },
]

export default function ReportView({ report, onReset }) {
  const [tab, setTab] = useState('overview')

  const info = report.instance_info || {}
  const skillOutputs = report.skill_outputs || {}
  const rootCauses = report.root_causes || []
  const actions = report.recommended_actions || []

  return (
    <div className="fade-up">
      {/* ── Header ── */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 24, flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div style={{ fontSize: 12, color: 'var(--txt-muted)', marginBottom: 4 }}>Analysis Complete</div>
          <h2 style={{ fontSize: 22, fontWeight: 800, letterSpacing: '-0.5px' }}>
            Debugging Report
          </h2>
        </div>
        <button className="btn-secondary" onClick={onReset} id="new-analysis-btn">
          ← New Analysis
        </button>
      </div>

      {/* ── Summary Card ── */}
      <div className="summary-card fade-up-1">
        <div className="summary-header">
          <div>
            <div className="summary-label">Instance</div>
            <div className="summary-instance">{report.instance_id}</div>
            <div className="summary-meta">
              <div className="summary-meta-item">
                <strong>{info.instance_type || '—'}</strong> · {info.availability_zone || report.region}
              </div>
              <div className="summary-meta-item">
                State: <strong style={{ color: info.state === 'running' ? 'var(--sev-low)' : 'var(--sev-high)' }}>
                  {info.state || '—'}
                </strong>
              </div>
              <div className="summary-meta-item">
                Logs: <strong>{report.total_log_events?.toLocaleString() || 0}</strong> events
                from <strong>{report.log_groups_analyzed?.length || 0}</strong> groups
              </div>
              <div className="summary-meta-item">
                Region: <strong>{report.region}</strong>
              </div>
            </div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="summary-label" style={{ marginBottom: 8 }}>Overall Severity</div>
            <SeverityBadge severity={report.overall_severity} size="lg" />
          </div>
        </div>

        {report.executive_summary && (
          <div className="exec-summary">{report.executive_summary}</div>
        )}
      </div>

      {/* ── Stats Row ── */}
      <div className="stats-row fade-up-2">
        <div className="stat-card">
          <div className="stat-card-label">Root Causes</div>
          <div className="stat-card-value">{rootCauses.length}</div>
          <div className="stat-card-sub">Identified and ranked</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Skills Run</div>
          <div className="stat-card-value">{Object.keys(skillOutputs).length}</div>
          <div className="stat-card-sub">AI analysis agents</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Timeline Events</div>
          <div className="stat-card-value">{report.timeline?.length || 0}</div>
          <div className="stat-card-sub">Chronological events</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Actions</div>
          <div className="stat-card-value">{actions.length}</div>
          <div className="stat-card-sub">Recommended fixes</div>
        </div>
      </div>

      {/* ── Tabs ── */}
      <div className="tabs fade-up-3">
        {TABS.map(t => (
          <button
            key={t.id}
            id={`tab-${t.id}`}
            className={`tab-btn ${tab === t.id ? 'active' : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {/* ═══════ TAB CONTENT ═════════════════════════════════════ */}

      {tab === 'overview' && (
        <div className="fade-up">
          {/* Root Cause */}
          {report.root_cause && (
            <div className="card" style={{ marginBottom: 20 }}>
              <div className="card-title">🎯 Primary Root Cause</div>
              <div style={{ fontSize: 15, fontWeight: 600, marginBottom: 8 }}>
                {report.root_cause}
              </div>
              {report.technical_summary && (
                <div style={{ fontSize: 13, color: 'var(--txt-secondary)', lineHeight: 1.65 }}>
                  {report.technical_summary}
                </div>
              )}
            </div>
          )}

          {/* Ranked Causes */}
          {rootCauses.length > 0 && (
            <div className="card" style={{ marginBottom: 20 }}>
              <div className="card-title">🔍 All Root Causes (Ranked)</div>
              <div className="cause-list">
                {rootCauses.map((c, i) => (
                  <div key={i} className="cause-item">
                    <div className="cause-rank">{i + 1}</div>
                    <div className="cause-body">
                      <div className="cause-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        {c.issue}
                        <SeverityBadge severity={c.severity} />
                      </div>
                      <div className="cause-desc">{c.cause}</div>
                      {c.fix && (
                        <div style={{
                          fontSize: 12, color: 'var(--teal-lt)', marginTop: 6,
                          background: 'rgba(20,184,166,0.07)', padding: '6px 10px',
                          borderRadius: 6, border: '1px solid rgba(20,184,166,0.15)',
                        }}>
                          💡 {c.fix}
                        </div>
                      )}
                      <div className="cause-source">Source: {c.source_skill?.replace('_', ' ')}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recommended Actions */}
          {actions.length > 0 && (
            <div className="card">
              <div className="card-title">⚡ Recommended Actions</div>
              <div className="action-list">
                {actions.map((a, i) => (
                  <div key={i} className="action-item">
                    <div className="action-header">
                      <span className="action-priority">P{a.priority}</span>
                      <span className="action-effort">⏱ {a.effort}</span>
                    </div>
                    <div className="action-desc">{a.action}</div>
                    {a.command && a.command !== 'N/A' && (
                      <div className="action-cmd">$ {a.command}</div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'skills' && (
        <div className="skills-grid">
          {Object.entries(skillOutputs).map(([name, data]) => (
            <SkillCard key={name} skillName={name} data={data} />
          ))}
        </div>
      )}

      {tab === 'timeline' && (
        <TimelineView timeline={report.timeline} />
      )}

      {tab === 'metrics' && (
        <MetricsChart metricsSnapshot={report.metrics_snapshot} />
      )}

      {tab === 'report' && (
        <div className="card fade-up">
          {/* Prevention */}
          {report.prevention_plan && (
            <div className="report-section">
              <div className="report-section-title">🛡 Prevention Plan</div>
              <div className="report-text">{report.prevention_plan}</div>
            </div>
          )}

          {/* Contributing Factors */}
          {report.contributing_factors?.length > 0 && (
            <div className="report-section">
              <div className="report-section-title">🔗 Contributing Factors</div>
              <div className="factor-list">
                {report.contributing_factors.map((f, i) => (
                  <div key={i} className="factor-item">
                    <span className="factor-bullet">▸</span>
                    {f}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Estimated Impact */}
          {report.estimated_impact && (
            <div className="report-section">
              <div className="report-section-title">💥 Estimated Impact</div>
              <div className="report-text">{report.estimated_impact}</div>
            </div>
          )}

          {/* Log Groups */}
          {report.log_groups_analyzed?.length > 0 && (
            <div className="report-section">
              <div className="report-section-title">📂 Log Groups Analyzed</div>
              <div className="log-groups-list">
                {report.log_groups_analyzed.map((g, i) => (
                  <span key={i} className="log-group-tag">{g}</span>
                ))}
              </div>
            </div>
          )}

          {/* Progress Log */}
          {report.progress_log?.length > 0 && (
            <div className="report-section">
              <div className="report-section-title">🔁 Pipeline Execution Log</div>
              <div style={{ background: 'rgba(0,0,0,0.4)', borderRadius: 8, padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: 4 }}>
                {report.progress_log.map((line, i) => (
                  <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--txt-secondary)' }}>
                    {line}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div style={{ marginTop: 16, fontSize: 11, color: 'var(--txt-muted)' }}>
            Analysis completed: {new Date(report.analysis_time).toLocaleString()}
          </div>
        </div>
      )}
    </div>
  )
}
