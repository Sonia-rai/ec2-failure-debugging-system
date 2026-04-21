import SeverityBadge from './SeverityBadge'

const SKILL_META = {
  log_summarizer:   { icon: '📋', label: 'Log Summarizer',    sub: 'Raw log condensation' },
  error_classifier: { icon: '🔍', label: 'Error Classifier',  sub: 'Failure type detection' },
  resource_analyzer:{ icon: '📊', label: 'Resource Analyzer', sub: 'CPU / Mem / Disk / Net' },
  pattern_detector: { icon: '🔎', label: 'Pattern Detector',  sub: 'Anomaly & recurrence' },
  fix_suggester:    { icon: '🛠️', label: 'Fix Suggester',     sub: 'Actionable remediation' },
}

export default function SkillCard({ skillName, data }) {
  const meta = SKILL_META[skillName] || { icon: '⚙️', label: skillName, sub: '' }
  const evidence = data?.supporting_evidence || []
  const immediateActions = data?.immediate_actions || []

  return (
    <div className={`skill-card ${skillName} fade-up`}>
      <div className="skill-header">
        <div className="skill-name-row">
          <div className={`skill-icon ${skillName}`}>{meta.icon}</div>
          <div>
            <div className="skill-title">{meta.label}</div>
            <div className="skill-subtitle">{meta.sub}</div>
          </div>
        </div>
        <SeverityBadge severity={data?.severity} />
      </div>

      {data?.issue && (
        <div className="skill-issue">{data.issue}</div>
      )}

      {data?.probable_cause && (
        <div className="skill-cause">{data.probable_cause}</div>
      )}

      {data?.failure_category && (
        <div style={{ marginBottom: 10 }}>
          <span style={{
            fontSize: 11, fontWeight: 700, padding: '3px 8px', borderRadius: 99,
            background: 'rgba(59,130,246,0.12)', color: 'var(--blue-lt)',
            border: '1px solid rgba(59,130,246,0.25)',
          }}>
            {data.failure_category}
            {data.confidence && ` · ${data.confidence} confidence`}
          </span>
        </div>
      )}

      {evidence.length > 0 && (
        <div className="skill-evidence">
          <div className="skill-evidence-label">Supporting Evidence</div>
          <div className="evidence-list">
            {evidence.slice(0, 3).map((e, i) => (
              <div key={i} className="evidence-item">{e}</div>
            ))}
          </div>
        </div>
      )}

      {immediateActions.length > 0 && (
        <div style={{ marginBottom: 10 }}>
          <div className="skill-evidence-label">Immediate Actions</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {immediateActions.slice(0, 2).map((a, i) => (
              <div key={i} style={{ fontSize: 12, background: 'rgba(0,0,0,0.3)', padding: '6px 10px', borderRadius: 6, color: 'var(--txt-secondary)' }}>
                <span style={{ color: 'var(--indigo-lt)', fontWeight: 700 }}>P{a.priority}.</span> {a.action}
                {a.command && a.command !== 'N/A' && (
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--teal-lt)', marginTop: 4, wordBreak: 'break-all' }}>
                    $ {a.command}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {data?.suggested_fix && (
        <div className="skill-fix">
          <div className="skill-fix-label">💡 Recommended Fix</div>
          {data.suggested_fix}
        </div>
      )}
    </div>
  )
}
