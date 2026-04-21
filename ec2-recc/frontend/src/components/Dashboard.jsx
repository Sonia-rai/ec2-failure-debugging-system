import { useState, useEffect } from 'react'
import { listInstances } from '../api'

const AWS_REGIONS = [
  'ap-south-1','ap-southeast-1','ap-southeast-2','ap-northeast-1','ap-northeast-2',
  'us-east-1','us-east-2','us-west-1','us-west-2',
  'eu-west-1','eu-west-2','eu-central-1','eu-north-1',
  'ca-central-1','sa-east-1','me-south-1','af-south-1',
]

const PIPELINE_STEPS = [
  { id: 'collect',    icon: '☁️', label: 'Fetching real EC2 data from AWS',         detail: 'CloudWatch Logs (auto-discovery), Metrics, EC2 Status' },
  { id: 'skills',     icon: '🤖', label: 'Running 5 AI analysis skills (Bedrock)',   detail: 'Log Summarizer · Error Classifier · Resource Analyzer · Pattern Detector · Fix Suggester' },
  { id: 'aggregate',  icon: '🔗', label: 'Aggregating and ranking root causes',      detail: 'Merging, deduplicating, and severity-ranking all findings' },
  { id: 'timeline',   icon: '⏱',  label: 'Building failure timeline',               detail: 'Chronological event sequence from logs + metrics' },
  { id: 'report',     icon: '📄', label: 'Generating structured incident report',    detail: 'Final synthesis via Claude on AWS Bedrock' },
]

export default function Dashboard({ onResult, onError }) {
  const [instanceId, setInstanceId] = useState('')
  const [region, setRegion] = useState('')
  const [lookback, setLookback] = useState(24)
  const [loading, setLoading] = useState(false)
  const [stepIndex, setStepIndex] = useState(-1)
  const [instances, setInstances] = useState([])
  const [loadingInstances, setLoadingInstances] = useState(false)

  // Load instances whenever the user picks a region
  useEffect(() => {
    if (!region) {
      setInstances([])
      return
    }
    setLoadingInstances(true)
    listInstances(region)
      .then(r => setInstances(r.data.instances || []))
      .catch(() => setInstances([]))
      .finally(() => setLoadingInstances(false))
  }, [region])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!instanceId.trim()) return

    setLoading(true)
    setStepIndex(0)

    // Simulate step progress (real progress is server-side, we animate client-side)
    const stepTimes = [4000, 25000, 3000, 2000, 8000]
    let cum = 0
    for (let i = 1; i < PIPELINE_STEPS.length; i++) {
      cum += stepTimes[i - 1]
      setTimeout(() => setStepIndex(i), cum)
    }

    try {
      const { analyzeInstance } = await import('../api')
      const res = await analyzeInstance({
        instance_id: instanceId.trim(),
        region,
        lookback_hours: lookback,
      })
      onResult(res.data.report)
    } catch (err) {
      onError(err?.response?.data?.detail || err.message || 'Analysis failed')
    } finally {
      setLoading(false)
      setStepIndex(-1)
    }
  }

  const progress = loading ? Math.min(95, ((stepIndex + 1) / PIPELINE_STEPS.length) * 100) : 0

  return (
    <>
      {/* ── Hero ── */}
      <div className="hero fade-up">
        <div className="hero-badge">
          <span>🚀</span> LangGraph + AWS Bedrock Multi-Agent Pipeline
        </div>
        <h2>EC2 Failure Debugger</h2>
        <p>
          Drop an EC2 instance ID to instantly run AI-powered root cause analysis
          across real CloudWatch logs, metrics, and status data.
        </p>
        <div className="hero-stats">
          <div className="hero-stat">
            <span className="hero-stat-value">5</span>
            <span className="hero-stat-label">Parallel AI Skills</span>
          </div>
          <div className="hero-stat">
            <span className="hero-stat-value">∞</span>
            <span className="hero-stat-label">Log Groups Auto-Discovered</span>
          </div>
          <div className="hero-stat">
            <span className="hero-stat-value">Real</span>
            <span className="hero-stat-label">AWS Data (boto3)</span>
          </div>
          <div className="hero-stat">
            <span className="hero-stat-value">Claude</span>
            <span className="hero-stat-label">Powered by Bedrock</span>
          </div>
        </div>
      </div>

      {/* ── Form ── */}
      {!loading ? (
        <form className="form-card fade-up-1" onSubmit={handleSubmit}>
          <div className="form-title">⚙️ Configure Analysis</div>

          <div className="form-grid" style={{ marginBottom: 16 }}>
            <div className="form-group" style={{ gridColumn: '1 / -1' }}>
              <label>EC2 Instance ID</label>
              <input
                id="instance-id-input"
                type="text"
                className="form-input mono"
                placeholder="i-0abc123def456789a"
                value={instanceId}
                onChange={e => setInstanceId(e.target.value)}
                required
                list="instance-suggestions"
              />
              {instances.length > 0 && (
                <datalist id="instance-suggestions">
                  {instances.map(inst => (
                    <option key={inst.instance_id} value={inst.instance_id}>
                      {inst.name} ({inst.state})
                    </option>
                  ))}
                </datalist>
              )}
              {instances.length > 0 && (
                <div style={{ marginTop: 8, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {instances.map(inst => (
                    <button
                      key={inst.instance_id}
                      type="button"
                      onClick={() => setInstanceId(inst.instance_id)}
                      style={{
                        padding: '4px 10px', borderRadius: 99, border: '1px solid var(--border)',
                        background: instanceId === inst.instance_id ? 'rgba(99,102,241,0.15)' : 'var(--bg-card)',
                        color: instanceId === inst.instance_id ? 'var(--indigo-lt)' : 'var(--txt-muted)',
                        fontSize: 11, cursor: 'pointer', fontFamily: 'var(--font-mono)',
                        borderColor: instanceId === inst.instance_id ? 'rgba(99,102,241,0.4)' : 'var(--border)',
                      }}
                    >
                      {inst.name !== inst.instance_id ? `${inst.name} · ` : ''}{inst.instance_id}
                      <span style={{
                        marginLeft: 4,
                        color: inst.state === 'running' ? 'var(--sev-low)' : 'var(--txt-muted)'
                      }}>
                        ● {inst.state}
                      </span>
                    </button>
                  ))}
                </div>
              )}
              {loadingInstances && (
                <div style={{ fontSize: 11, color: 'var(--txt-muted)', marginTop: 4 }}>
                  Loading instances…
                </div>
              )}
            </div>
          </div>

          <div className="form-grid" style={{ marginBottom: 20 }}>
            <div className="form-group">
              <label>AWS Region</label>
              <select
                id="region-select"
                className="form-select"
                value={region}
                onChange={e => setRegion(e.target.value)}
                required
              >
                <option value="" disabled>— select a region —</option>
                {AWS_REGIONS.map(r => (
                  <option key={r} value={r}>{r}</option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label>Log Lookback Window</label>
              <select
                id="lookback-select"
                className="form-select"
                value={lookback}
                onChange={e => setLookback(Number(e.target.value))}
              >
                <option value={1}>Last 1 hour</option>
                <option value={6}>Last 6 hours</option>
                <option value={12}>Last 12 hours</option>
                <option value={24}>Last 24 hours</option>
                <option value={48}>Last 48 hours</option>
                <option value={72}>Last 72 hours</option>
                <option value={168}>Last 7 days</option>
              </select>
            </div>
          </div>

          <button id="run-analysis-btn" type="submit" className="btn-analyze">
            🔍 Run AI Analysis
          </button>

          <div style={{ marginTop: 16, display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center' }}>
            {PIPELINE_STEPS.map(s => (
              <span key={s.id} style={{
                fontSize: 11, color: 'var(--txt-muted)',
                display: 'flex', alignItems: 'center', gap: 4,
              }}>
                {s.icon} {s.label.split(' (')[0]}
              </span>
            ))}
          </div>
        </form>
      ) : (
        /* ── Loading ── */
        <div className="loading-container">
          <div className="loading-spinner">
            <div className="spinner-ring" />
            <div className="spinner-ring" />
            <div className="spinner-ring" />
          </div>

          <div>
            <div className="loading-title">Analysing {instanceId}</div>
            <div className="loading-subtitle" style={{ marginTop: 4 }}>
              Region: {region} · Last {lookback}h · Claude on Bedrock
            </div>
          </div>

          <div className="progress-steps" style={{ width: '100%' }}>
            {PIPELINE_STEPS.map((step, i) => (
              <div
                key={step.id}
                className={`progress-step ${i === stepIndex ? 'active' : i < stepIndex ? 'done' : ''}`}
              >
                <span className="step-icon">
                  {i < stepIndex ? '✅' : i === stepIndex ? step.icon : '⏳'}
                </span>
                <div className="step-text">
                  <div style={{ fontWeight: 500 }}>{step.label}</div>
                  <div style={{ fontSize: 11, color: 'var(--txt-muted)', marginTop: 2 }}>{step.detail}</div>
                </div>
              </div>
            ))}
          </div>

          <div style={{ width: '100%' }}>
            <div className="progress-bar-wrap">
              <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
            </div>
            <div style={{ fontSize: 11, color: 'var(--txt-muted)', marginTop: 6, textAlign: 'right' }}>
              {Math.round(progress)}% complete
            </div>
          </div>
        </div>
      )}
    </>
  )
}
