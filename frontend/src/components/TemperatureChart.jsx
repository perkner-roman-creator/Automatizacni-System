import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import './TemperatureChart.css'

function downsample(arr, maxPoints = 300) {
  if (!arr || arr.length <= maxPoints) return arr || []
  const step = Math.ceil(arr.length / maxPoints)
  const result = []
  for (let i = 0; i < arr.length; i += step) {
    result.push(arr[i])
  }
  return result
}

export default function TemperatureChart({ data, loading, hoursRange = 1 }) {
  console.log('TemperatureChart render - data length:', data?.length, 'loading:', loading, 'hoursRange:', hoursRange)
  
  if (loading) {
    return (
      <div className="chart-container">
        <h3>Teplota a Metriky v čase</h3>
        <div style={{ height: '300px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94a3b8' }}>
          Načítám data...
        </div>
      </div>
    )
  }

  if (!data || data.length === 0) {
    return (
      <div className="chart-container">
        <h3>Teplota a Metriky v čase</h3>
        <div style={{ height: '300px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94a3b8' }}>
          Žádná data dostupná
        </div>
      </div>
    )
  }

  try {
    let prepared = data.map(d => {
      let time = 'N/A'
      let dateKey = '' // Pro agregaci podle dne
      if (d.timestamp) {
        try {
          const date = new Date(d.timestamp)
          // Formátování podle časového rozsahu
          if (hoursRange <= 1) {
            // Pro 1 hodinu: jen čas
            time = date.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' })
          } else if (hoursRange <= 24) {
            // Pro 24 hodin: datum + čas
            time = date.toLocaleString('cs-CZ', { 
              day: 'numeric', 
              month: 'numeric',
              hour: '2-digit', 
              minute: '2-digit' 
            })
          } else {
            // Pro 7 dní: den v týdnu + datum (Ne 8.2, Po 9.2)
            const weekday = date.toLocaleDateString('cs-CZ', { weekday: 'short' })
            const day = date.getDate()
            const month = date.getMonth() + 1
            time = `${weekday} ${day}.${month}`
            // Klíč pro seskupení podle dne
            dateKey = `${date.getFullYear()}-${month}-${day}`
          }
        } catch (e) {
          console.error('Error parsing timestamp:', d.timestamp, e)
        }
      }
      return {
        time,
        dateKey,
        temperature: d.temperature || 0,
        pressure: d.pressure || 0,
        vibration: d.vibration || 0,
        power: d.power_consumption || 0,
        timestamp: d.timestamp
      }
    }).reverse()

    // Pro 7 dní agreguj data podle dne (průměrné hodnoty)
    if (hoursRange > 24) {
      const dailyData = {}
      prepared.forEach(item => {
        if (!dailyData[item.dateKey]) {
          dailyData[item.dateKey] = {
            time: item.time,
            temperature: [],
            pressure: [],
            vibration: [],
            power: []
          }
        }
        dailyData[item.dateKey].temperature.push(item.temperature)
        dailyData[item.dateKey].pressure.push(item.pressure)
        dailyData[item.dateKey].vibration.push(item.vibration)
        dailyData[item.dateKey].power.push(item.power)
      })

      // Vypočítej průměry
      prepared = Object.keys(dailyData).sort().map(key => {
        const day = dailyData[key]
        const avg = (arr) => arr.reduce((a, b) => a + b, 0) / arr.length
        return {
          time: day.time,
          temperature: avg(day.temperature),
          pressure: avg(day.pressure),
          vibration: avg(day.vibration),
          power: avg(day.power)
        }
      })
    }

    const chartData = downsample(prepared)

    console.log('Chart data prepared:', chartData.length, 'items')

    return (
      <div className="chart-container">
        <h3>Teplota a Metriky v čase</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey="time" stroke="#94a3b8" />
          <YAxis stroke="#94a3b8" />
          <Tooltip 
            contentStyle={{ 
              background: '#1e293b', 
              border: '1px solid #334155',
              borderRadius: '8px',
              color: '#f1f5f9'
            }} 
          />
          <Legend />
          <Line type="monotone" dataKey="temperature" stroke="#ef4444" strokeWidth={2} name="Teplota (°C)" />
          <Line type="monotone" dataKey="pressure" stroke="#3b82f6" strokeWidth={2} name="Tlak (bar)" />
          <Line type="monotone" dataKey="vibration" stroke="#f59e0b" strokeWidth={2} name="Vibrace (G)" />
        </LineChart>
      </ResponsiveContainer>
    </div>
    )
  } catch (error) {
    console.error('Error rendering chart:', error)
    return (
      <div className="chart-container">
        <h3>Teplota a Metriky v čase</h3>
        <div style={{ height: '300px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#f87171' }}>
          Chyba při vykreslování grafu: {error.message}
        </div>
      </div>
    )
  }
}
