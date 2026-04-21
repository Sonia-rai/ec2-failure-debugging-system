export default function SeverityBadge({ severity, size = 'md' }) {
  const s = (severity || 'LOW').toUpperCase()
  return (
    <span className={`sev-badge ${s} ${size === 'lg' ? 'lg' : ''}`}>
      <span className="sev-badge-dot" />
      {s}
    </span>
  )
}
