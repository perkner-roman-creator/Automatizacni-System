import { useState, useEffect } from 'react'
import axios from 'axios'
import { Activity, Server, AlertTriangle, TrendingUp, Zap, LogOut, User, Settings, Factory } from 'lucide-react'
import './App.css'
import MachineCard from './components/MachineCard'
import TemperatureChart from './components/TemperatureChart'
import StatsCard from './components/StatsCard'
import LoginPage from './pages/LoginPage'
import UsersPage from './pages/UsersPage'
import MESPage from './pages/MESPage'
import { useAuth } from './hooks/useAuth'
import { ToastProvider, useToast } from './components/ToastProvider'

const API_BASE = 'http://127.0.0.1:8000'

console.log('App.jsx loaded')

function AppInner() {
  console.log('App component rendering')
  const { user, loading: authLoading, logout, isAdmin } = useAuth()
  const { push: notify } = useToast()
  const [machines, setMachines] = useState([])
  const [health, setHealth] = useState(null)
  const [stats, setStats] = useState(null)
  const [alertsCount, setAlertsCount] = useState(0)
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(true)
  const [machineLoading, setMachineLoading] = useState(false)
  const [exportLoading, setExportLoading] = useState(false)
  const [selectedMachine, setSelectedMachine] = useState(null)
  const [machineData, setMachineData] = useState([])
  const [thresholds, setThresholds] = useState([])
  const [hoursRange, setHoursRange] = useState(1)
  console.log('hoursRange state:', hoursRange)
  const [view, setView] = useState('dashboard') // 'dashboard' nebo 'users'
  const [productionMetrics, setProductionMetrics] = useState(null)
  const [currentWorkOrder, setCurrentWorkOrder] = useState(null)
  const [productionLogs, setProductionLogs] = useState([])
  const [oeeData, setOeeData] = useState(null)
  const [machineOverview, setMachineOverview] = useState({})
  const [liveMetrics, setLiveMetrics] = useState(null)
  const [isEditingOrder, setIsEditingOrder] = useState(false)
  const [simulationRunning, setSimulationRunning] = useState(false)
  const [orderForm, setOrderForm] = useState({
    product_name: '',
    target_quantity: '',
    priority: 'low',
    planned_end: ''
  })

  // Všechny hooks na začátku - PŘED podmínkami!
  useEffect(() => {
    if (user) {
      fetchData()
      const interval = setInterval(fetchData, 5000) // Refresh every 5 seconds
      return () => clearInterval(interval)
    }
  }, [user])

  useEffect(() => {
    if (user && selectedMachine) {
      console.log('Fetching machine data for machine', selectedMachine, 'hours:', hoursRange)
      fetchMachineData(selectedMachine, hoursRange)
    }
  }, [selectedMachine, hoursRange, user])

  useEffect(() => {
    if (!user || !selectedMachine) {
      setSimulationRunning(false)
      return
    }
    fetchSimulationStatus(selectedMachine)
  }, [selectedMachine, user])

  useEffect(() => {
    if (!user || !selectedMachine || !simulationRunning) {
      return
    }
    const interval = setInterval(() => {
      fetchMachineData(selectedMachine, hoursRange)
      fetchSimulationStatus(selectedMachine)
    }, 5000)
    return () => clearInterval(interval)
  }, [simulationRunning, selectedMachine, hoursRange, user])

  useEffect(() => {
    if (!user || !selectedMachine) {
      setLiveMetrics(null)
      return
    }

    const token = localStorage.getItem('token') || ''
    const url = `${API_BASE}/api/mes/machines/${selectedMachine}/live?hours=${hoursRange}&interval=5&token=${encodeURIComponent(token)}`
    const eventSource = new EventSource(url)

    eventSource.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data)
        setLiveMetrics(payload)
      } catch (error) {
        console.error('Failed to parse live metrics', error)
      }
    }

    eventSource.onerror = () => {
      eventSource.close()
    }

    return () => {
      eventSource.close()
    }
  }, [selectedMachine, hoursRange, user])

  useEffect(() => {
    if (isEditingOrder) {
      return
    }
    if (currentWorkOrder) {
      setOrderForm({
        product_name: currentWorkOrder.product_name || '',
        target_quantity: String(currentWorkOrder.target_quantity ?? ''),
        priority: currentWorkOrder.priority || 'low',
        planned_end: currentWorkOrder.planned_end
          ? new Date(currentWorkOrder.planned_end).toISOString().slice(0, 10)
          : ''
      })
    } else {
      setOrderForm({
        product_name: '',
        target_quantity: '',
        priority: 'low',
        planned_end: ''
      })
    }
  }, [currentWorkOrder, isEditingOrder])


  if (authLoading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Načítání...</p>
      </div>
    )
  }

  if (!user) {
    return <LoginPage />
  }

  const fetchMachineOverview = async (machinesList) => {
    if (!machinesList || machinesList.length === 0) {
      setMachineOverview({})
      return
    }

    const entries = await Promise.all(
      machinesList.map(async (machine) => {
        const [workOrderRes, logsRes] = await Promise.all([
          axios.get(`${API_BASE}/api/mes/work-orders?machine_id=${machine.id}`).catch(() => ({ data: [] })),
          axios.get(`${API_BASE}/api/mes/production-logs?machine_id=${machine.id}&hours=1`).catch(() => ({ data: [] }))
        ])

        const allOrders = workOrderRes.data || []
        const activeOrder = allOrders.find((order) => order.status === 'in_progress')
        const workOrder = activeOrder || allOrders[0] || null
        const logs = logsRes.data || []
        const produced = logs.reduce((sum, log) => sum + log.quantity, 0)
        const good = logs.filter((log) => log.is_good).reduce((sum, log) => sum + log.quantity, 0)
        const rejects = produced - good
        const qualityRate = produced > 0 ? good / produced : 0
        const lastProductionAt = logs.length > 0 ? logs[logs.length - 1].timestamp : null

        return [machine.id, {
          workOrder,
          producedLastHour: produced,
          qualityRate,
          rejectCount: rejects,
          lastProductionAt
        }]
      })
    )

    setMachineOverview(Object.fromEntries(entries))
  }

  const fetchData = async () => {
    try {
      console.log('Fetching dashboard data...')
      const [machinesRes, healthRes, alertsRes, metricsRes] = await Promise.all([
        axios.get(`${API_BASE}/api/machines`),
        axios.get(`${API_BASE}/health`),
        axios.get(`${API_BASE}/api/alerts`),
        axios.get(`${API_BASE}/api/mes/dashboard/overview`).catch(err => {
          console.log('Production metrics not available:', err.message)
          return { data: null }
        })
      ])
      console.log('Data fetched successfully')
      setMachines(machinesRes.data)
      await fetchMachineOverview(machinesRes.data)
      setHealth(healthRes.data)
      setAlerts(alertsRes.data || [])
      setAlertsCount(alertsRes.data?.length || 0)
      setProductionMetrics(metricsRes.data)
      console.log('Production metrics:', metricsRes.data)
      setLoading(false)
    } catch (error) {
      console.error('Error fetching data:', error)
      notify('error', 'Chyba při načítání dat')
      setLoading(false)
    }
  }

  const fetchMachineData = async (machineId, hours = 1) => {
    try {
      setMachineLoading(true)
      const url1 = `${API_BASE}/api/machines/${machineId}/data?hours=${hours}`
      const url2 = `${API_BASE}/api/machines/${machineId}/statistics?hours=${hours}`
      const url3 = `${API_BASE}/api/machines/${machineId}/thresholds`
      console.log('Fetching from URLs:', { url1, url2, url3 })
      
      const [dataRes, statsRes, thresholdsRes, workOrderRes, logsRes, oeeRes] = await Promise.all([
        axios.get(url1),
        axios.get(url2),
        axios.get(url3),
        axios.get(`${API_BASE}/api/mes/work-orders?machine_id=${machineId}`).catch(() => ({ data: [] })),
        axios.get(`${API_BASE}/api/mes/production-logs?machine_id=${machineId}&hours=${hours}`).catch(() => ({ data: [] })),
        axios.get(`${API_BASE}/api/mes/oee/${machineId}?days=7`).catch(() => ({ data: [] }))
      ])
      console.log('Machine data fetched:', dataRes.data.length, 'items')
      console.log('First item:', dataRes.data[0])
      console.log('Machine stats:', statsRes.data)
      setMachineData(dataRes.data)
      setStats(statsRes.data)
      setThresholds(thresholdsRes.data)
      const allOrders = workOrderRes.data || []
      const activeOrder = allOrders.find((order) => order.status === 'in_progress')
      setCurrentWorkOrder(activeOrder || allOrders[0] || null)
      setProductionLogs(logsRes.data)
      setOeeData(oeeRes.data)
    } catch (error) {
      console.error('Error fetching machine data:', error)
      notify('error', 'Chyba při načítání detailu stroje')
    } finally {
      setMachineLoading(false)
    }
  }

  const saveThreshold = async (metric, warn_threshold, critical_threshold) => {
    try {
      await axios.post(`${API_BASE}/api/thresholds`, {
        machine_id: selectedMachine,
        metric,
        warn_threshold: warn_threshold ? Number(warn_threshold) : null,
        critical_threshold: critical_threshold ? Number(critical_threshold) : null,
        is_active: true
      })
      await fetchMachineData(selectedMachine, hoursRange)
    } catch (error) {
      console.error('Error saving threshold', error)
    }
  }

  const getThresholdValue = (metric, field) => {
    const t = thresholds.find(th => th.metric === metric)
    return t ? t[field] ?? '' : ''
  }

  const doDownload = async (url, filename) => {
    try {
      setExportLoading(true)
      const res = await fetch(url)
      if (!res.ok) throw new Error('Export selhal')
      const blob = await res.blob()
      const link = document.createElement('a')
      link.href = URL.createObjectURL(blob)
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(link.href)
      notify('success', 'Export dokončen')
    } catch (err) {
      console.error('Export error', err)
      notify('error', err.message || 'Export selhal')
    } finally {
      setExportLoading(false)
    }
  }

  const exportCsv = () => {
    if (!selectedMachine) return
    const url = `${API_BASE}/api/export/machine-data?machine_id=${selectedMachine}&hours=${hoursRange}`
    doDownload(url, `machine_${selectedMachine}_${hoursRange}h.csv`)
  }

  const exportPdf = () => {
    if (!selectedMachine) return
    const url = `${API_BASE}/api/export/machine-data-pdf?machine_id=${selectedMachine}&hours=${hoursRange}`
    doDownload(url, `machine_${selectedMachine}_${hoursRange}h.pdf`)
  }

  const fetchSimulationStatus = async (machineId) => {
    try {
      const res = await axios.get(`${API_BASE}/api/mes/machines/${machineId}/simulate/status`)
      setSimulationRunning(Boolean(res.data?.running))
    } catch (error) {
      setSimulationRunning(false)
    }
  }

  const startSimulation = async () => {
    if (!selectedMachine) return
    try {
      await axios.post(`${API_BASE}/api/mes/machines/${selectedMachine}/simulate/start?interval=5`)
      setSimulationRunning(true)
      notify('success', 'Simulace vyroby spustena')
    } catch (error) {
      console.error('Start simulation failed', error)
      notify('error', 'Nepodarilo se spustit simulaci')
    }
  }

  const stopSimulation = async () => {
    if (!selectedMachine) return
    try {
      await axios.post(`${API_BASE}/api/mes/machines/${selectedMachine}/simulate/stop`)
      setSimulationRunning(false)
      notify('success', 'Simulace vyroby zastavena')
    } catch (error) {
      console.error('Stop simulation failed', error)
      notify('error', 'Nepodarilo se zastavit simulaci')
    }
  }

  const startWorkOrder = async () => {
    if (!currentWorkOrder) return
    try {
      await axios.post(`${API_BASE}/api/mes/work-orders/${currentWorkOrder.id}/start`)
      await fetchMachineData(selectedMachine, hoursRange)
      notify('success', 'Výroba spuštěna')
    } catch (error) {
      console.error('Start work order failed', error)
      notify('error', 'Nepodařilo se spustit výrobu')
    }
  }

  const pauseWorkOrder = async () => {
    if (!currentWorkOrder) return
    try {
      await axios.put(`${API_BASE}/api/mes/work-orders/${currentWorkOrder.id}`, { status: 'on_hold' })
      await fetchMachineData(selectedMachine, hoursRange)
      notify('success', 'Výroba pozastavena')
    } catch (error) {
      console.error('Pause work order failed', error)
      notify('error', 'Nepodařilo se pozastavit výrobu')
    }
  }

  const completeWorkOrder = async () => {
    if (!currentWorkOrder) return
    try {
      await axios.post(`${API_BASE}/api/mes/work-orders/${currentWorkOrder.id}/complete`)
      await fetchMachineData(selectedMachine, hoursRange)
      notify('success', 'Výroba dokončena')
    } catch (error) {
      console.error('Complete work order failed', error)
      notify('error', 'Nepodařilo se dokončit výrobu')
    }
  }

  const saveWorkOrderEdits = async () => {
    if (!currentWorkOrder) return
    try {
      const payload = {
        product_name: orderForm.product_name,
        target_quantity: orderForm.target_quantity === '' ? null : Number(orderForm.target_quantity),
        priority: orderForm.priority,
        planned_end: orderForm.planned_end ? new Date(orderForm.planned_end).toISOString() : null
      }
      await axios.put(`${API_BASE}/api/mes/work-orders/${currentWorkOrder.id}`, payload)
      setIsEditingOrder(false)
      await fetchMachineData(selectedMachine, hoursRange)
      notify('success', 'Zakázka upravena')
    } catch (error) {
      console.error('Update work order failed', error)
      notify('error', 'Nepodařilo se upravit zakázku')
    }
  }

  const resolveAlert = async (id) => {
    try {
      await axios.patch(`${API_BASE}/api/alerts/${id}/resolve`)
      // Refresh alerts and stats after resolve
      const alertsRes = await axios.get(`${API_BASE}/api/alerts`)
      setAlerts(alertsRes.data || [])
      setAlertsCount(alertsRes.data?.length || 0)
      if (selectedMachine) {
        await fetchMachineData(selectedMachine, hoursRange)
      }
      notify('success', 'Upozornění vyřešeno')
    } catch (e) {
      console.error('Resolve alert failed', e)
      notify('error', 'Nepodařilo se vyřešit upozornění')
    }
  }

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Načítání přístrojové desky...</p>
      </div>
    )
  }

  const detailProduced = productionLogs.reduce((sum, log) => sum + log.quantity, 0)
  const detailGood = productionLogs.filter((log) => log.is_good).reduce((sum, log) => sum + log.quantity, 0)
  const detailRejects = detailProduced - detailGood
  const detailQualityRate = detailProduced > 0 ? (detailGood / detailProduced) * 100 : 0
  const detailLastProduction = productionLogs.length > 0
    ? new Date(productionLogs[productionLogs.length - 1]?.timestamp).toLocaleTimeString('cs-CZ')
    : '--:--'
  const liveProduced = liveMetrics?.produced ?? detailProduced
  const liveRejects = liveMetrics?.rejects ?? detailRejects
  const liveQualityRate = liveMetrics?.quality_rate != null
    ? liveMetrics.quality_rate * 100
    : detailQualityRate
  const liveLastProduction = liveMetrics?.last_production_at
    ? new Date(liveMetrics.last_production_at).toLocaleTimeString('cs-CZ')
    : detailLastProduction
  const liveWorkOrder = liveMetrics?.work_order || null
  const displayWorkOrder = liveWorkOrder || currentWorkOrder
  const displayProduced = displayWorkOrder?.produced_quantity ?? 0
  const displayTarget = displayWorkOrder?.target_quantity ?? 0
  const orderProgress = displayTarget > 0
    ? Math.min((displayProduced / displayTarget) * 100, 100)
    : 0
  const orderStatusLabel = displayWorkOrder?.status === 'in_progress'
    ? 'PROBÍHÁ'
    : displayWorkOrder?.status === 'completed'
      ? 'DOKONČENO'
      : displayWorkOrder?.status === 'planned'
        ? 'PLÁNOVÁNO'
        : displayWorkOrder?.status === 'on_hold'
          ? 'POZASTAVENO'
          : displayWorkOrder?.status
            ? displayWorkOrder.status.toUpperCase()
            : 'ŽÁDNÁ'

  const dashboardGoodLastHour = Object.values(machineOverview).reduce(
    (sum, item) => sum + Math.max((item?.producedLastHour ?? 0) - (item?.rejectCount ?? 0), 0),
    0
  )


  return (
    <div className="app">
      <header className="header">
        <div className="header-content">
          <div className="logo">
            <Activity size={32} />
            <h1>Výrobní řídicí systém</h1>
          </div>
          <div className="health-status">
            <div className="user-info">
              <User size={18} />
              <span>{user.username}</span>
            </div>
            <div className={`status-badge ${health?.status === 'healthy' ? 'healthy' : 'warning'}`}>
              {health?.status === 'healthy' ? 'AKTIVNÍ' : health?.status?.toUpperCase()}
            </div>
            <button 
              className={`settings-btn ${view === 'users' ? 'active' : ''}`}
              onClick={() => setView(view === 'users' ? 'dashboard' : 'users')}
              title="Uživatelé"
            >
              <Settings size={18} />
            </button>
            <button 
              className={`settings-btn ${view === 'mes' ? 'active' : ''}`}
              onClick={() => setView(view === 'mes' ? 'dashboard' : 'mes')}
              title="MES - Řízení výroby"
            >
              <Factory size={18} />
            </button>
            <button className="logout-btn" onClick={logout}>
              <LogOut size={18} />
              Odhlásit
            </button>
          </div>
        </div>
      </header>

      <main className="main">
        {view === 'users' ? (
          <UsersPage />
        ) : view === 'mes' ? (
          <MESPage user={user} />
        ) : (
        <div className="dashboard-grid">
          {/* Overview Stats */}
          <div className="stats-row">
            <StatsCard
              icon={<Server size={24} />}
              title="Celkem Strojů"
              value={machines.length}
              color="#3b82f6"
            />
            <StatsCard
              icon={<Activity size={24} />}
              title="Aktivní Stroje"
              value={machines.filter(m => m.is_active).length}
              color="#10b981"
            />
            <StatsCard
              icon={<AlertTriangle size={24} />}
              title="Aktivní Upozornění"
              value={alertsCount}
              color="#f59e0b"
            />
            <StatsCard
              icon={<Zap size={24} />}
              title="Dnes vyrobeno"
              value={dashboardGoodLastHour}
              color="#f97316"
            />
          </div>

          {/* Production Metrics */}
          {productionMetrics && productionMetrics.avg_oee !== undefined && (
            <div className="production-section">
              <h2><Factory size={20} /> Výrobní Ukazatele</h2>
              <div className="stats-row production-metrics">
                <StatsCard
                  icon={<TrendingUp size={24} />}
                  title="Průměrné OEE"
                  value={`${((productionMetrics.avg_oee || 0) * 100).toFixed(1)}%`}
                  color="#6366f1"
                />
                <StatsCard
                  icon={<Zap size={24} />}
                  title="Výroba Dnes"
                  value={productionMetrics.production_today || 0}
                  color="#ec4899"
                />
                <StatsCard
                  icon={<Activity size={24} />}
                  title="Kvalita"
                  value={`${(productionMetrics.quality_rate || 0).toFixed(1)}%`}
                  color="#10b981"
                />
              </div>
            </div>
          )}

          {/* Machines Grid */}
          <div className="machines-section">
            <h2><Server size={20} /> Přehled Strojů</h2>
            <div className="machines-grid">
              {machines.map(machine => (
                <MachineCard
                  key={machine.id}
                  machine={machine}
                  overview={machineOverview[machine.id]}
                  onClick={() => setSelectedMachine(machine.id)}
                  isSelected={selectedMachine === machine.id}
                />
              ))}
            </div>
          </div>

          {/* Machine Details */}
          {selectedMachine && stats && (
            <div className="machine-details">
              <h2><TrendingUp size={20} /> {stats.machine_name} - Analytika</h2>

              <div className="detail-toolbar">
                <div className="export-buttons">
                  <button className="export-btn" onClick={exportPdf} disabled={exportLoading}>
                    {exportLoading ? 'Generuji...' : 'Export PDF'}
                  </button>
                </div>
              </div>
              
              <div className="detail-stats">
                <div className="detail-stat">
                  <span className="label">Měření</span>
                  <span className="value">{stats.total_measurements}</span>
                </div>
                <div className="detail-stat">
                  <span className="label">Průměrná Teplota</span>
                  <span className="value">{stats.avg_temperature?.toFixed(1)}°C</span>
                </div>
                <div className="detail-stat">
                  <span className="label">Průměrný Tlak</span>
                  <span className="value">{stats.avg_pressure?.toFixed(2)} bar</span>
                </div>
                <div className="detail-stat">
                  <span className="label">Provozní Doba</span>
                  <span className="value">{stats.uptime_percentage?.toFixed(1)}%</span>
                </div>
              </div>

              {/* Current Work Order */}
              <div className="work-order-card">
                <h3>🎯 Aktuální Výrobní Zakázka</h3>
                <div className="work-order-content">
                  <div className="work-order-header">
                    <div className="order-title">
                      <strong>{displayWorkOrder?.product_name || 'Bez zakázky'}</strong>
                      <span className="order-number">{displayWorkOrder?.order_number ? `#${displayWorkOrder.order_number}` : '—'}</span>
                    </div>
                    <span className={`status-badge status-${displayWorkOrder?.status || 'none'}`}>
                      {orderStatusLabel}
                    </span>
                  </div>
                  <div className="order-actions">
                    <button className="order-btn" onClick={startWorkOrder} disabled={!currentWorkOrder || !isAdmin} title={!isAdmin ? 'Pouze admin' : undefined}>
                      Spustit
                    </button>
                    <button className="order-btn" onClick={pauseWorkOrder} disabled={!currentWorkOrder || !isAdmin} title={!isAdmin ? 'Pouze admin' : undefined}>
                      Pozastavit
                    </button>
                    <button className="order-btn order-btn-primary" onClick={completeWorkOrder} disabled={!currentWorkOrder || !isAdmin} title={!isAdmin ? 'Pouze admin' : undefined}>
                      Dokoncit
                    </button>
                    <button className="order-btn" onClick={() => setIsEditingOrder(!isEditingOrder)} disabled={!currentWorkOrder || !isAdmin} title={!isAdmin ? 'Pouze admin' : undefined}>
                      {isEditingOrder ? 'Zavrit editaci' : 'Upravit'}
                    </button>
                    <button
                      className="order-btn"
                      onClick={startSimulation}
                      disabled={!currentWorkOrder || simulationRunning || !isAdmin}
                      title={!isAdmin ? 'Pouze admin' : undefined}
                    >
                      Spustit simulaci
                    </button>
                    <button
                      className="order-btn"
                      onClick={stopSimulation}
                      disabled={!simulationRunning || !isAdmin}
                      title={!isAdmin ? 'Pouze admin' : undefined}
                    >
                      Zastavit simulaci
                    </button>
                  </div>
                  <div className="order-progress">
                    <div className="progress-info">
                      <span>{displayProduced} / {displayTarget} ks</span>
                      <span>{orderProgress.toFixed(1)}%</span>
                    </div>
                    <div className="progress-bar-container">
                      <div 
                        className="progress-bar-fill" 
                        style={{ width: `${orderProgress}%` }}
                      ></div>
                    </div>
                  </div>
                  <div className="order-meta">
                    <div className="meta-item">
                      <span className="meta-label">Priorita:</span>
                      <span className={`priority-badge priority-${displayWorkOrder?.priority || 'low'}`}>
                        {displayWorkOrder?.priority === 'high' ? '🔴 VYSOKÁ' : displayWorkOrder?.priority === 'medium' ? '🟠 STŘEDNÍ' : '🟢 NÍZKÁ'}
                      </span>
                    </div>
                    <div className="meta-item">
                      <span className="meta-label">Termín:</span>
                      <span>
                        {displayWorkOrder?.planned_end
                          ? new Date(displayWorkOrder.planned_end).toLocaleDateString('cs-CZ')
                          : '—'}
                      </span>
                    </div>
                  </div>
                  {isAdmin && isEditingOrder && currentWorkOrder && (
                    <div className="order-edit">
                      <div className="order-edit-grid">
                        <label>
                          Produkt
                          <input
                            type="text"
                            value={orderForm.product_name}
                            onChange={(e) => setOrderForm({ ...orderForm, product_name: e.target.value })}
                          />
                        </label>
                        <label>
                          Mnozstvi
                          <input
                            type="number"
                            min="0"
                            value={orderForm.target_quantity}
                            onChange={(e) => setOrderForm({ ...orderForm, target_quantity: e.target.value })}
                          />
                        </label>
                        <label>
                          Priorita
                          <select
                            value={orderForm.priority}
                            onChange={(e) => setOrderForm({ ...orderForm, priority: e.target.value })}
                          >
                            <option value="low">Nizka</option>
                            <option value="medium">Stredni</option>
                            <option value="high">Vysoka</option>
                          </select>
                        </label>
                        <label>
                          Termin
                          <input
                            type="date"
                            value={orderForm.planned_end}
                            onChange={(e) => setOrderForm({ ...orderForm, planned_end: e.target.value })}
                          />
                        </label>
                      </div>
                      <div className="order-edit-actions">
                        <button className="order-btn order-btn-primary" onClick={saveWorkOrderEdits}>
                          Ulozit zmeny
                        </button>
                        <button className="order-btn" onClick={() => setIsEditingOrder(false)}>
                          Zrusit
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Real-time Production Monitoring */}
              <div className="production-monitoring">
                <h3>⚡ Výrobní Monitoring</h3>
                <div className="monitoring-grid">
                  <div className="monitoring-card">
                    <div className="monitoring-icon">📦</div>
                    <div className="monitoring-content">
                      <span className="monitoring-label">Vyrobeno (poslední hodina)</span>
                      <span className="monitoring-value">{liveProduced} ks</span>
                    </div>
                  </div>
                  <div className="monitoring-card">
                    <div className="monitoring-icon">✅</div>
                    <div className="monitoring-content">
                      <span className="monitoring-label">Kvalita</span>
                      <span className="monitoring-value">
                        {liveQualityRate.toFixed(1)}%
                      </span>
                    </div>
                  </div>
                  <div className="monitoring-card">
                    <div className="monitoring-icon">⏱️</div>
                    <div className="monitoring-content">
                      <span className="monitoring-label">Poslední výroba</span>
                      <span className="monitoring-value monitoring-time">
                        {liveLastProduction}
                      </span>
                    </div>
                  </div>
                  <div className="monitoring-card">
                    <div className="monitoring-icon">🚫</div>
                    <div className="monitoring-content">
                      <span className="monitoring-label">Zmetky</span>
                      <span className="monitoring-value monitoring-reject">
                        {liveRejects} ks
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* OEE Metrics Chart */}
              {oeeData && oeeData.length > 0 && (
                <div className="oee-chart-card">
                  <h3>📊 Celková efektivita (7 dní)</h3>
                  <div className="oee-grid">
                    {oeeData.slice(-7).map((oee, idx) => (
                      <div key={idx} className="oee-day-card">
                        <div className="oee-date">{new Date(oee.date).toLocaleDateString('cs-CZ', { weekday: 'short', day: 'numeric', month: 'numeric' })}</div>
                        <div className="oee-value-main">{(oee.oee * 100).toFixed(1)}%</div>
                        <div className="oee-components">
                          <div className="oee-component">
                            <span className="oee-label">Dostupnost</span>
                            <span className="oee-value">{(oee.availability * 100).toFixed(0)}%</span>
                          </div>
                          <div className="oee-component">
                            <span className="oee-label">Výkon</span>
                            <span className="oee-value">{(oee.performance * 100).toFixed(0)}%</span>
                          </div>
                          <div className="oee-component">
                            <span className="oee-label">Kvalita</span>
                            <span className="oee-value">{(oee.quality * 100).toFixed(0)}%</span>
                          </div>
                        </div>
                        <div className="oee-production">
                          <span>{oee.good_count} / {oee.total_count} ks</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="alerts-card">
                <h3>Aktivní upozornění</h3>
                <div className="alerts-list">
                  {(alerts.filter(a => a.machine_id === selectedMachine)).length === 0 ? (
                    <div style={{ color: '#94a3b8' }}>Žádná aktivní upozornění pro tento stroj</div>
                  ) : (
                    alerts
                      .filter(a => a.machine_id === selectedMachine)
                      .sort((a,b) => new Date(b.timestamp) - new Date(a.timestamp))
                      .map(a => (
                        <div key={a.id} className={`alert-row ${a.severity}`} style={{ display:'flex', alignItems:'center', justifyContent:'space-between', padding:'8px 12px', border:'1px solid #334155', borderRadius:8, marginBottom:8 }}>
                          <div>
                            <div style={{ fontWeight:600 }}>{a.title}</div>
                            <div style={{ fontSize:12, color:'#94a3b8' }}>{a.alert_type} • {new Date(a.timestamp).toLocaleString('cs-CZ')} • {a.description}</div>
                          </div>
                          <button onClick={() => resolveAlert(a.id)} className="resolve-btn">Označit jako vyřešené</button>
                        </div>
                      ))
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
        )}
      </main>
    </div>
  )
}

function App() {
  return (
    <ToastProvider>
      <AppInner />
    </ToastProvider>
  )
}

export default App
