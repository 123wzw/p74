import React, { useState } from 'react'
import CircuitCanvas from './components/CircuitCanvas.jsx'
import PartLibrary from './components/PartLibrary.jsx'
import SimulationPanel from './components/SimulationPanel.jsx'
import DesignPanel from './components/DesignPanel.jsx'
import OpentronsPanel from './components/OpentronsPanel.jsx'
import OptimizationPanel from './components/OptimizationPanel.jsx'
import PlateLayoutEditor from './components/PlateLayoutEditor.jsx'

export default function App() {
  const [activeView, setActiveView] = useState('designer')
  const [circuitParts, setCircuitParts] = useState([])
  const [selectedPart, setSelectedPart] = useState(null)

  const views = [
    { id: 'designer', label: '电路设计' },
    { id: 'simulation', label: '仿真分析' },
    { id: 'optimize', label: '参数优化' },
    { id: 'plate', label: '板位布局' },
    { id: 'opentrons', label: '机器人控制' },
    { id: 'library', label: '元件库' }
  ]

  const handleAddPart = (part) => {
    const newPart = {
      ...part,
      instanceId: `${part.id}-${Date.now()}`,
      position: circuitParts.length,
      x: 0,
      y: 0
    }
    setCircuitParts([...circuitParts, newPart])
  }

  const handleRemovePart = (instanceId) => {
    const removed = circuitParts.find(p => p.instanceId === instanceId)
    const removedPos = removed?.position
    const remaining = circuitParts
      .filter(p => p.instanceId !== instanceId)
      .map(p => ({
        ...p,
        position: p.position > removedPos ? p.position - 1 : p.position
      }))
    setCircuitParts(remaining)
  }

  const handleSelectPart = (part) => {
    setSelectedPart(part)
  }

  const handlePartsReorder = (instanceId, newPosition) => {
    const moved = circuitParts.find(p => p.instanceId === instanceId)
    if (!moved) return
    const oldPosition = moved.position
    if (oldPosition === newPosition) return

    const updated = circuitParts.map(p => {
      if (p.instanceId === instanceId) {
        return { ...p, position: newPosition }
      }
      if (oldPosition < newPosition && p.position > oldPosition && p.position <= newPosition) {
        return { ...p, position: p.position - 1 }
      }
      if (oldPosition > newPosition && p.position >= newPosition && p.position < oldPosition) {
        return { ...p, position: p.position + 1 }
      }
      return p
    })
    setCircuitParts(updated)
  }

  return (
    <div className="app-container">
      <header className="app-header">
        <div>
          <h1>SynBio Circuit Designer</h1>
          <div className="subtitle">合成生物学基因线路设计与仿真平台</div>
        </div>
        <nav className="app-nav">
          {views.map(view => (
            <button
              key={view.id}
              className={`nav-btn ${activeView === view.id ? 'active' : ''}`}
              onClick={() => setActiveView(view.id)}
            >
              {view.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="main-content">
        {activeView === 'designer' && (
          <>
            <aside className="sidebar">
              <PartLibrary onAddPart={handleAddPart} />
            </aside>
            <div className="workspace">
              <DesignPanel
                circuitParts={circuitParts}
                selectedPart={selectedPart}
                onRemovePart={handleRemovePart}
                onSelectPart={handleSelectPart}
              />
              <CircuitCanvas
                parts={circuitParts}
                onSelectPart={handleSelectPart}
                selectedPart={selectedPart}
                onPartsReorder={handlePartsReorder}
              />
            </div>
          </>
        )}

        {activeView === 'simulation' && (
          <SimulationPanel circuitParts={circuitParts} />
        )}

        {activeView === 'optimize' && (
          <OptimizationPanel circuitParts={circuitParts} />
        )}

        {activeView === 'plate' && (
          <PlateLayoutEditor circuitParts={circuitParts} />
        )}

        {activeView === 'opentrons' && (
          <OpentronsPanel circuitParts={circuitParts} />
        )}

        {activeView === 'library' && (
          <div className="workspace" style={{ padding: '24px' }}>
            <PartLibrary onAddPart={handleAddPart} fullView />
          </div>
        )}
      </main>

      <footer className="status-bar">
        <div>
          <span className="status-indicator">
            <span className="status-dot connected"></span>
            已连接到服务器
          </span>
        </div>
        <div>SynBio Platform v1.0.0</div>
      </footer>
    </div>
  )
}
