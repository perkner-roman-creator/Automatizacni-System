import { test, expect } from '@playwright/test'

const machines = [
  {
    id: 1,
    machine_code: 'MC-1001',
    name: 'Lis 1000',
    type: 'Press',
    location: 'Hala A',
    is_active: true
  },
  {
    id: 2,
    machine_code: 'MC-1002',
    name: 'Laser 5kW',
    type: 'Laser',
    location: 'Hala B',
    is_active: false
  }
]

const health = {
  status: 'healthy',
  timestamp: '2024-01-01T00:00:00Z',
  database: 'healthy',
  scheduler: 'running',
  simulator: 'enabled'
}

const machineData = [
  {
    timestamp: '2024-01-01T10:00:00Z',
    temperature: 24.5,
    pressure: 1.2,
    vibration: 0.03
  },
  {
    timestamp: '2024-01-01T10:05:00Z',
    temperature: 24.9,
    pressure: 1.18,
    vibration: 0.032
  }
]

const machineStats = {
  machine_name: 'Lis 1000',
  total_measurements: 2,
  avg_temperature: 24.7,
  avg_pressure: 1.19,
  uptime_percentage: 85.0
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/machines', route => route.fulfill({ json: machines }))
  await page.route('**/health', route => route.fulfill({ json: health }))
  await page.route('**/api/machines/1/data**', route => route.fulfill({ json: machineData }))
  await page.route('**/api/machines/1/statistics**', route => route.fulfill({ json: machineStats }))
})

test('dashboard renders machines and shows detail analytics', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('heading', { name: 'Automatizační Systém' })).toBeVisible()
  await expect(page.getByText('Celkem Strojů')).toBeVisible()
  await expect(page.getByText('Lis 1000')).toBeVisible()

  await page.getByText('Lis 1000').click()
  await expect(page.getByText('Lis 1000 - Analytika')).toBeVisible()
  await expect(page.getByText('24.7°C')).toBeVisible()
  await expect(page.getByText('1.19 bar')).toBeVisible()
  await expect(page.getByText('85.0%')).toBeVisible()
})
