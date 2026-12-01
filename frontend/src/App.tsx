import { useEffect, useState } from 'react'
import { API_BASE } from './services/config'
import ConnectionBadge from './features/realtime/ConnectionBadge'
import LocationConfigWizard from './features/config/LocationConfigWizard'
import SensorList from './features/sensors/SensorList'
import CommandPanel from './features/commands/CommandPanel'
import EventFeed from './features/alerts/EventFeed'
import ActuatorPanel from './features/actuators/ActuatorPanel'
import ExecutionLog from './features/actuators/ExecutionLog'
import OverviewPanel from './features/overview/OverviewPanel'
import StrategyPanel from './features/automation/StrategyPanel'

const REQUIRED_SECTIONS = [
  { id: 'sensors', name: 'Sensors', description: 'Monitor temperature, humidity, light, and soil moisture.' },
  { id: 'config', name: 'Configuration', description: 'Configure greenhouse thresholds and system rules.' },
  { id: 'automation', name: 'Automation', description: 'Set up automated watering and climate triggers.' },
  { id: 'overview', name: 'Overview', description: 'High-level telemetry and status dashboard.' },
  { id: 'controls', name: 'Controls', description: 'Manual overrides for fans, pumps, and lighting.' },
  { id: 'events', name: 'Events', description: 'System alerts and historical event logs.' },
]

export default function App() {
  const [apiStatus, setApiStatus] = useState<'checking' | 'ok' | 'error'>('checking')
  // Bumped whenever locations/zones change so the sensor zone pickers reload
  const [configVersion, setConfigVersion] = useState(0)

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((res) => res.json())
      .then((data) => {
        if (data?.status === 'ok') setApiStatus('ok')
        else setApiStatus('error')
      })
      .catch(() => setApiStatus('error'))
  }, [])

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col font-sans">
      {/* Header Bar */}
      <header className="border-b border-slate-800 bg-slate-950/50 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <span className="text-2xl">🌱</span>
          <h1 className="text-xl font-bold tracking-tight text-emerald-400">Smart Greenhouse</h1>
        </div>

        <div className="flex items-center space-x-6">
          <span className="text-sm text-slate-400 font-medium">Home Dashboard</span>
          <ConnectionBadge />
          <div className="flex items-center space-x-2 text-sm font-medium bg-slate-800 px-3 py-1 rounded-full border border-slate-700">
            <span>API:</span>
            {apiStatus === 'checking' && (
              <span className="flex items-center text-amber-400">
                <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse mr-1.5" /> Checking...
              </span>
            )}
            {apiStatus === 'ok' && (
              <span className="flex items-center text-emerald-400">
                <span className="w-2 h-2 rounded-full bg-emerald-400 mr-1.5" /> OK
              </span>
            )}
            {apiStatus === 'error' && (
              <span className="flex items-center text-rose-400">
                <span className="w-2 h-2 rounded-full bg-rose-400 mr-1.5" /> Offline
              </span>
            )}
          </div>
        </div>
      </header>

      {/* Main Hero & Dashboard Area */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-12 flex flex-col items-center">
        <div className="text-center max-w-2xl mb-12">
          <h2 className="text-4xl font-extrabold text-white tracking-tight sm:text-5xl mb-4">
            Smart Greenhouse
          </h2>
          <p className="text-lg text-slate-400">
            Monitor and control your greenhouse environment in real-time.
          </p>
        </div>

        {/* 6 Stable Section Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 w-full">
          {REQUIRED_SECTIONS.filter((s) => s.id !== 'overview' && s.id !== 'controls' && s.id !== 'events').map((section) => (
            <div
              key={section.id}
              id={section.id}
              className="bg-slate-800/60 border border-slate-700/60 hover:border-slate-600 rounded-xl p-6 flex flex-col justify-between transition shadow-lg"
            >
              <div>
                <h3 className="text-xl font-semibold text-slate-100 mb-2">
                  {section.name}
                </h3>
                <p className="text-sm text-slate-400">
                  {section.description}
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-slate-700/40 flex items-center justify-between">
                <span className="inline-flex items-center text-xs font-semibold px-2.5 py-1 rounded bg-slate-700/80 text-amber-300">
                  Coming soon
                </span>
                <span className="text-xs font-mono text-slate-500">#{section.id}</span>
              </div>
            </div>
          ))}
        </div>

        {/* Phase 4: configuration wizard + sensors with zone pickers.
            Light panel so the light-themed components stay readable on the dark page. */}
        <div className="w-full mt-12 space-y-8 rounded-xl bg-white p-6 text-gray-900 shadow-lg">
          <div id="overview"><OverviewPanel refreshKey={configVersion} /></div>
          <LocationConfigWizard onChanged={() => setConfigVersion((v) => v + 1)} />
          <SensorList refreshKey={configVersion} />
          <ActuatorPanel />
          <ExecutionLog />
          <div id="controls"><CommandPanel /></div>
          <div id="events"><EventFeed refreshKey={configVersion} /></div>
          <StrategyPanel refreshKey={configVersion} />
        </div>
      </main>
    </div>
  )
}