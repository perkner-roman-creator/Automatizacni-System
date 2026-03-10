import './StatsCard.css'

export default function StatsCard({ icon, title, value, color }) {
  return (
    <div className="stats-card" style={{ borderColor: color + '40' }}>
      <div className="stats-icon" style={{ background: color + '20', color }}>
        {icon}
      </div>
      <div className="stats-content">
        <div className="stats-title">{title}</div>
        <div className="stats-value">{value}</div>
      </div>
    </div>
  )
}
