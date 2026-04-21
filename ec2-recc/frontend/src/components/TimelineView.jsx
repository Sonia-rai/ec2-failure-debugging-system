import SeverityBadge from './SeverityBadge'

const TYPE_LABEL = {
  LOG_EVENT:            'Log',
  METRIC_ANOMALY:       'Metric',
  STATUS_CHECK_FAILURE: 'Status',
  AWS_EVENT:            'AWS',
}

function formatTs(ts) {
  if (!ts) return '—'
  try {
    return new Date(ts).toLocaleString(undefined, {
      month: 'short', day: 'numeric',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
      hour12: false,
    })
  } catch {
    return ts
  }
}

export default function TimelineView({ timeline }) {
  if (!timeline || timeline.length === 0) {
    return (
      <div className="card" style={{ textAlign: 'center', padding: 40 }}>
        <div style={{ fontSize: 40, marginBottom: 12 }}>🕐</div>
        <div style={{ color: 'var(--txt-muted)' }}>No timeline events to display</div>
      </div>
    )
  }

  return (
    <div className="card fade-up">
      <div className="card-title">⏱ Failure Timeline — {timeline.length} events</div>
      <div className="timeline">
        {timeline.map((ev, i) => (
          <div key={i} className="timeline-item">
            <div className={`timeline-dot ${ev.severity || 'LOW'}`} />
            <div className="timeline-event">
              <div className="timeline-event-header">
                <span className="timeline-type">
                  {TYPE_LABEL[ev.type] || ev.type}
                </span>
                <SeverityBadge severity={ev.severity} />
                <span className="timeline-ts">{formatTs(ev.timestamp)}</span>
              </div>
              <div className="timeline-desc">{ev.description}</div>
              {ev.source && (
                <div className="timeline-source" style={{ marginTop: 4 }}>
                  Source: {ev.source}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
