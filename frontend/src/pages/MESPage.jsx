import { useState, useEffect } from 'react'
import axios from 'axios'
import './MESPage.css'

export default function MESPage({ user }) {
  const isAdmin = Boolean(user?.is_admin)
  const [editPlanId, setEditPlanId] = useState(null)
  const [editPlan, setEditPlan] = useState({})
  const [saving, setSaving] = useState(false)

  const handleEditPlan = (plan) => {
    setEditPlanId(plan.id)
    setEditPlan({ ...plan, planned_end: plan.planned_end ? plan.planned_end.slice(0, 10) : '' })
  }

  const handleEditPlanChange = (e) => {
    const { name, value } = e.target
    setEditPlan((prev) => ({ ...prev, [name]: value }))
  }

  const handleSavePlan = async () => {
    setSaving(true)
    try {
      await axios.put(`/api/mes/production-plans/${editPlanId}`, {
        planned_end: editPlan.planned_end
      })
      setEditPlanId(null)
      setEditPlan({})
      fetchMESData()
    } catch (e) {
      alert('Chyba při ukládání termínu!')
    }
    setSaving(false)
  }

  const handleCancelEdit = () => {
    setEditPlanId(null)
    setEditPlan({})
  }
  const [dashboard, setDashboard] = useState(null)
  const [workOrders, setWorkOrders] = useState([])
  const [materials, setMaterials] = useState([])
  const [productionPlans, setProductionPlans] = useState([])
  const [maintenanceTasks, setMaintenanceTasks] = useState([])
  const [activeTab, setActiveTab] = useState('dashboard')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (user) {
      fetchMESData()
    }
  }, [user, activeTab])

  const fetchMESData = async () => {
    try {
      setLoading(true)
      
      if (activeTab === 'dashboard') {
        const dashRes = await axios.get('/api/mes/dashboard/overview')
        setDashboard(dashRes.data)
      } else if (activeTab === 'orders') {
        const ordersRes = await axios.get('/api/mes/work-orders?limit=20')
        setWorkOrders(ordersRes.data)
      } else if (activeTab === 'materials') {
        const materialsRes = await axios.get('/api/mes/materials')
        setMaterials(materialsRes.data)
      } else if (activeTab === 'planning') {
        const plansRes = await axios.get('/api/mes/production-plans?limit=20')
        setProductionPlans(plansRes.data)
      } else if (activeTab === 'maintenance') {
        const maintenanceRes = await axios.get('/api/mes/maintenance-tasks?limit=20')
        setMaintenanceTasks(maintenanceRes.data)
      }
      
      setLoading(false)
    } catch (error) {
      console.error('Error fetching MES data:', error)
      setLoading(false)
    }
  }

  const getStatusBadgeClass = (status) => {
    const statusMap = {
      'planned': 'status-planned',
      'in_progress': 'status-in-progress',
      'completed': 'status-completed',
      'cancelled': 'status-cancelled',
      'paused': 'status-paused'
    }
    return statusMap[status] || 'status-default'
  }

  const getStatusLabel = (status) => {
    const statusMap = {
      'planned': 'Plánováno',
      'released': 'Uvolněno',
      'in_progress': 'Probíhá',
      'completed': 'Dokončeno',
      'cancelled': 'Zrušeno',
      'paused': 'Pozastaveno'
    }
    return statusMap[status] || status
  }

  const getMaterialTypeLabel = (materialType) => {
    const typeMap = {
      'raw_material': 'Surovina',
      'component': 'Komponent',
      'packaging': 'Obal'
    }
    return typeMap[materialType] || materialType
  }

  const getMaintenanceTypeLabel = (taskType) => {
    const typeMap = {
      'preventive': 'Preventivní',
      'corrective': 'Opravná',
      'inspection': 'Inspekce'
    }
    return typeMap[taskType] || taskType
  }

  const getUnitLabel = (unit) => {
    const unitMap = {
      'pcs': 'ks'
    }
    return unitMap[unit] || unit
  }

  return (
    <div className="mes-page">
      <header className="mes-header">
        <h1>📊 Řízení výroby, zakázek a materiálů</h1>
      </header>

      <div className="mes-tabs">
        <button 
          className={activeTab === 'dashboard' ? 'tab-active' : ''}
          onClick={() => setActiveTab('dashboard')}
        >
          📈 Přehled
        </button>
        <button 
          className={activeTab === 'orders' ? 'tab-active' : ''}
          onClick={() => setActiveTab('orders')}
        >
          📋 Výrobní zakázky
        </button>
        <button 
          className={activeTab === 'materials' ? 'tab-active' : ''}
          onClick={() => setActiveTab('materials')}
        >
          📦 Materiály
        </button>
        <button 
          className={activeTab === 'planning' ? 'tab-active' : ''}
          onClick={() => setActiveTab('planning')}
        >
          🗓️ Plánování
        </button>
        <button 
          className={activeTab === 'maintenance' ? 'tab-active' : ''}
          onClick={() => setActiveTab('maintenance')}
        >
          🧰 Údržba
        </button>
      </div>

      {loading ? (
        <div className="loading-container">
          <div className="spinner"></div>
          <p>Načítání...</p>
        </div>
      ) : (
        <>
          {/* DASHBOARD TAB */}
          {activeTab === 'dashboard' && dashboard && (
            <div className="mes-dashboard">
              <div className="stats-grid">
                <div className="stat-card">
                  <div className="stat-icon">📋</div>
                  <div className="stat-content">
                    <h3>Výrobní zakázky</h3>
                    <div className="stat-number">{dashboard.work_orders.active}</div>
                    <div className="stat-label">Aktivních / {dashboard.work_orders.total} celkem</div>
                  </div>
                </div>

                <div className="stat-card">
                  <div className="stat-icon">✅</div>
                  <div className="stat-content">
                    <h3>Produkce dnes</h3>
                    <div className="stat-number">{dashboard.production_today.good}</div>
                    <div className="stat-label">{dashboard.production_today.rejected} zmetků</div>
                  </div>
                </div>


                <div className="stat-card">
                  <div className="stat-icon">📦</div>
                  <div className="stat-content">
                    <h3>Materiály pod minimem</h3>
                    <div className="stat-number">{dashboard.low_stock_materials}</div>
                    <div className="stat-label">Vyžaduje doplnění</div>
                  </div>
                </div>

                <div className="stat-card oee-card">
                  <div className="stat-icon">📊</div>
                  <div className="stat-content">
                    <h3>Celková efektivita (7 dní)</h3>
                    <div className="stat-number">{(dashboard.avg_oee_7days * 100).toFixed(1)}%</div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* WORK ORDERS TAB */}
          {activeTab === 'orders' && (
            <div className="mes-section">
              <h2>Výrobní zakázky</h2>
              <div className="table-container">
                <table className="mes-table">
                  <thead>
                    <tr>
                      <th>Číslo zakázky</th>
                      <th>Produkt</th>
                      <th>Stav</th>
                      <th>Dokončení</th>
                      <th>Priorita</th>
                      <th>Zákazník</th>
                    </tr>
                  </thead>
                  <tbody>
                    {workOrders.map(order => (
                      <tr key={order.id}>
                        <td><strong>{order.order_number}</strong></td>
                        <td>{order.product_name}</td>
                        <td>
                          <span className={`status-badge ${getStatusBadgeClass(order.status)}`}>
                            {order.status === 'in_progress' ? 'Probíhá' : 
                             order.status === 'completed' ? 'Dokončeno' :
                             order.status === 'planned' ? 'Plánováno' : order.status}
                          </span>
                        </td>
                        <td>
                          {order.produced_quantity} / {order.target_quantity}
                          <div className="progress-bar">
                            <div 
                              className="progress-fill" 
                              style={{width: `${(order.produced_quantity / order.target_quantity * 100)}%`}}
                            ></div>
                          </div>
                        </td>
                        <td>
                          <span className="priority-badge" style={{background: order.priority > 7 ? '#ef4444' : order.priority > 5 ? '#f59e0b' : '#10b981'}}>
                            {order.priority}/10
                          </span>
                        </td>
                        <td>{order.customer || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* MATERIALS TAB */}
          {activeTab === 'materials' && (
            <div className="mes-section">
              <h2>Skladové materiály</h2>
              <div className="table-container">
                <table className="mes-table">
                  <thead>
                    <tr>
                      <th>Kód</th>
                      <th>Název</th>
                      <th>Typ</th>
                      <th>Stav skladu</th>
                      <th>Minimum</th>
                      <th>Umístění</th>
                    </tr>
                  </thead>
                  <tbody>
                    {materials.map(material => {
                      const isLow = material.current_stock < material.min_stock
                      return (
                        <tr key={material.id} className={isLow ? 'low-stock-row' : ''}>
                          <td><strong>{material.material_code}</strong></td>
                          <td>{material.material_name}</td>
                          <td>{getMaterialTypeLabel(material.material_type)}</td>
                          <td>
                            <span className={isLow ? 'stock-low' : 'stock-ok'}>
                              {material.current_stock} {getUnitLabel(material.unit)}
                            </span>
                            {isLow && <span className="warning-icon"> ⚠️</span>}
                          </td>
                          <td>{material.min_stock} {getUnitLabel(material.unit)}</td>
                          <td>{material.location}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}


          {/* PLANNING TAB */}
          {activeTab === 'planning' && (
            <div className="mes-section">
              <h2>Plánování výroby</h2>
              <div className="table-container">
                <table className="mes-table">
                  <thead>
                    <tr>
                      <th>Plán</th>
                      <th>Produkt</th>
                      <th>Stroj</th>
                      <th>Stav</th>
                      <th>Množství</th>
                      <th>Termín</th>
                      {isAdmin && <th>Akce</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {productionPlans.map(plan => (
                      <tr key={plan.id}>
                        <td><strong>{plan.plan_code}</strong></td>
                        <td>{plan.product_name}</td>
                        <td>{plan.machine_id ? `Stroj #${plan.machine_id}` : '-'}</td>
                        <td>
                          <span className={`status-badge ${getStatusBadgeClass(plan.status)}`}>
                            {getStatusLabel(plan.status)}
                          </span>
                        </td>
                        <td>{plan.target_quantity}</td>
                        <td className="plan-edit-cell">
                          {isAdmin && editPlanId === plan.id ? (
                            <input
                              type="date"
                              name="planned_end"
                              value={editPlan.planned_end || ''}
                              onChange={handleEditPlanChange}
                              disabled={saving}
                              className="plan-edit-input"
                            />
                          ) : (
                            plan.planned_end
                              ? new Date(plan.planned_end).toLocaleDateString('cs-CZ')
                              : '-'
                          )}
                        </td>
                        {isAdmin && (
                          <td className="plan-edit-cell">
                            {editPlanId === plan.id ? (
                              <div className="plan-edit-actions">
                                <button className="plan-edit-btn primary" onClick={handleSavePlan} disabled={saving}>
                                  {saving ? 'Ukládám...' : 'Uložit změny'}
                                </button>
                                <button className="plan-edit-btn ghost" onClick={handleCancelEdit} disabled={saving}>
                                  Zrušit
                                </button>
                              </div>
                            ) : (
                              <button className="plan-edit-btn edit" onClick={() => handleEditPlan(plan)}>
                                Editovat
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* MAINTENANCE TAB */}
          {activeTab === 'maintenance' && (
            <div className="mes-section">
              <h2>Údržba</h2>
              <div className="table-container">
                <table className="mes-table">
                  <thead>
                    <tr>
                      <th>Stroj</th>
                      <th>Typ</th>
                      <th>Stav</th>
                      <th>Plán</th>
                      <th>Technik</th>
                      <th>Popis</th>
                    </tr>
                  </thead>
                  <tbody>
                    {maintenanceTasks.map(task => (
                      <tr key={task.id}>
                        <td>Stroj #{task.machine_id}</td>
                        <td>{getMaintenanceTypeLabel(task.task_type)}</td>
                        <td>
                          <span className={`status-badge ${getStatusBadgeClass(task.status)}`}>
                            {getStatusLabel(task.status)}
                          </span>
                        </td>
                        <td>
                          {task.scheduled_at
                            ? new Date(task.scheduled_at).toLocaleDateString('cs-CZ')
                            : '-'}
                        </td>
                        <td>{task.assigned_to || '-'}</td>
                        <td>{task.description || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

        </>
      )}
    </div>
  )
}
