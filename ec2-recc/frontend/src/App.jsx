import { useState } from 'react'
import Dashboard from './components/Dashboard'
import ReportView from './components/ReportView'

export default function App() {
  const [phase, setPhase] = useState('idle') // 'idle' | 'results' | 'error'
  const [report, setReport] = useState(null)
  const [errorMsg, setErrorMsg] = useState('')

  const handleResult = (r) => {
    setReport(r)
    setPhase('results')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleError = (msg) => {
    setErrorMsg(msg)
    setPhase('error')
  }

  const handleReset = () => {
    setPhase('idle')
    setReport(null)
    setErrorMsg('')
  }

  return (
    <>
      <div className="app-bg" />
      <div className="app-root">
        {/* ── Navbar ── */}
        <nav className="navbar">
          <div className="nav-brand">
            <div className="nav-brand-icon">🛡</div>
            <div>
              <h1>EC2 Debugger</h1>
              <span>Multi-agent AI · AWS Bedrock · LangGraph</span>
            </div>
          </div>
          <div className="nav-pill">
            <span className="nav-pill-dot" />
            AWS Bedrock Connected
          </div>
        </nav>

        {/* ── Main ── */}
        <main className="page">
          {phase === 'idle' && (
            <Dashboard onResult={handleResult} onError={handleError} />
          )}

          {phase === 'results' && report && (
            <ReportView report={report} onReset={handleReset} />
          )}

          {phase === 'error' && (
            <div className="error-card fade-up">
              <div className="error-icon">⚠️</div>
              <div className="error-title">Analysis Failed</div>
              <div className="error-msg">{errorMsg}</div>
              <button className="btn-secondary" onClick={handleReset} id="retry-btn">
                ← Try Again
              </button>
            </div>
          )}
        </main>
      </div>
    </>
  )
}
