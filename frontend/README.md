# Frontend Dashboard

Modern React dashboard for Python Automation Toolkit.

## Features

- ✅ Real-time machine monitoring
- ✅ Interactive charts (Recharts)
- ✅ System health status
- ✅ Responsive design
- ✅ Auto-refresh every 5 seconds
- ✅ Dark theme

## Tech Stack

- React 18
- Vite
- Axios
- Recharts
- Lucide React Icons

## Setup

1. **Install dependencies:**
   ```bash
   cd frontend
   npm install
   ```

2. **Start development server:**
   ```bash
   npm run dev
   ```

3. **Build for production:**
   ```bash
   npm run build
   ```

## Usage

Dashboard will be available at: http://localhost:3000

Make sure the backend API is running at: http://localhost:8000

## Features Detail

### Overview Cards
- Total Machines
- Active Machines
- Active Alerts
- Database Status

### Machines Grid
- Click any machine to see details
- Real-time status indicators
- Machine type badges
- Location info

### Machine Analytics
- Temperature, Pressure, Vibration charts
- 24h statistics
- Uptime percentage
- Total measurements count

## Development

The dashboard automatically proxies API requests to the backend server, so no CORS issues during development.
