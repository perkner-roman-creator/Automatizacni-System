import { Server, Zap } from 'lucide-react'
import './MachineCard.css'

export default function MachineCard({ machine, overview, onClick, isSelected }) {
  const workOrder = overview?.workOrder
  const producedLastHour = overview?.producedLastHour ?? 0
  const qualityRate = overview?.qualityRate ?? 0
  const rejectCount = overview?.rejectCount ?? 0
  const lastProductionAt = overview?.lastProductionAt
  const progress = workOrder && workOrder.target_quantity
    ? Math.min((workOrder.produced_quantity / workOrder.target_quantity) * 100, 100)
    : 0
  const orderTitle = workOrder?.status === 'in_progress'
    ? 'Aktualni vyrobni zakazka'
    : 'Posledni vyrobni zakazka'
  const statusLabel = workOrder?.status === 'in_progress'
    ? 'PROBIHA'
    : workOrder?.status === 'planned'
      ? 'PLANOVANO'
      : workOrder?.status === 'on_hold'
        ? 'POZASTAVENO'
        : workOrder?.status === 'completed'
          ? 'DOKONCENO'
          : 'NEZNAMY'

  return (
    <div 
      className={`machine-card ${isSelected ? 'selected' : ''}`}
      onClick={onClick}
    >
      <div className="machine-header">
        <Server size={20} />
        <span className="machine-type">{machine.type}</span>
      </div>
      
      <h3 className="machine-name">{machine.name}</h3>
      <div className="machine-code">{machine.machine_code}</div>
      
      <div className="machine-status">
        <div className={`status-indicator ${machine.is_active ? 'active' : 'inactive'}`}>
          <Zap size={16} />
          {machine.is_active ? 'Aktivní' : 'Neaktivní'}
        </div>
      </div>

      {machine.location && (
        <div className="machine-location">
          📍 {machine.location}
        </div>
      )}

      <div className="machine-overview">
        <div className="overview-title">{orderTitle}</div>
        {workOrder ? (
          <div className="overview-order">
            <div className="order-line">
              <span className="order-name">{workOrder.product_name}</span>
              <span className="order-status">{statusLabel}</span>
            </div>
            <div className="order-progress">
              <div className="order-progress-text">
                {workOrder.produced_quantity} / {workOrder.target_quantity} ks
              </div>
              <div className="order-progress-bar">
                <div className="order-progress-fill" style={{ width: `${progress}%` }}></div>
              </div>
            </div>
          </div>
        ) : (
          <div className="overview-empty">Zadna aktivni zakazka</div>
        )}

        <div className="overview-metrics">
          <div className="overview-metric">
            <span className="metric-label">Vyrobeno/h</span>
            <span className="metric-value">{producedLastHour} ks</span>
          </div>
          <div className="overview-metric">
            <span className="metric-label">Kvalita</span>
            <span className="metric-value">{(qualityRate * 100).toFixed(1)}%</span>
          </div>
          <div className="overview-metric">
            <span className="metric-label">Zmetky</span>
            <span className="metric-value metric-rejects">{rejectCount} ks</span>
          </div>
          <div className="overview-metric">
            <span className="metric-label">Posledni vyroba</span>
            <span className="metric-value">{lastProductionAt ? new Date(lastProductionAt).toLocaleTimeString('cs-CZ') : '--:--'}</span>
          </div>
        </div>
      </div>
    </div>
  )
}
