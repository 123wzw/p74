import React, { useState, useEffect } from 'react'
import * as d3 from 'd3'
import { api } from '../services/api.js'

export default function SimulationPanel({ circuitParts }) {
  const [activeTab, setActiveTab] = useState('simulate')
  const [simulationResult, setSimulationResult] = useState(null)
  const [isSimulating, setIsSimulating] = useState(false)
  const [config, setConfig] = useState({
    tStart: 0,
    tEnd: 100,
    tPoints: 1000,
    method: 'LSODA'
  })
  const [steadyStates, setSteadyStates] = useState(null)
  const [parameterScan, setParameterScan] = useState(null)
  const chartRef = React.useRef(null)

  const tabs = [
    { id: 'simulate', label: '时间仿真' },
    { id: 'steady', label: '稳态分析' },
    { id: 'scan', label: '参数扫描' }
  ]

  const buildCircuitStructure = () => {
    const sorted = [...circuitParts].sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
    const promoters = sorted.filter(p => p.type === 'promoter')
    const genes = sorted.filter(p => p.type === 'cds')
    const rbsList = sorted.filter(p => p.type === 'rbs')

    const circuit = {
      promoters: {},
      genes: {}
    }

    if (genes.length === 0) return circuit

    const proteinNames = genes.map((g, i) => {
      const match = g.name?.match(/(LacI|TetR|CI|AraC|GFP|RFP|BFP|mCherry|EYFP|EGFP|mKate)/i)
      if (match) return match[1]
      return `Protein${String.fromCharCode(65 + i)}`
    })

    if (genes.length === 1) {
      const p = promoters[0]
      const g = genes[0]
      const proteinName = proteinNames[0]
      const mrnaName = `mRNA_${proteinName}`

      circuit.promoters['P1'] = {
        type: 'constitutive',
        strength: 'alpha_1'
      }

      circuit.genes['gene_1'] = {
        promoter: 'P1',
        rbs: 'beta_1',
        protein: proteinName,
        degradation: `delta_${proteinName.slice(-1)}`,
        mrna_degradation: `delta_m${proteinName.slice(-1)}`
      }

    } else if (genes.length === 2) {
      const [pA, pB] = proteinNames
      circuit.promoters = {
        'P1': { type: 'regulated', regulator: pB, mode: 'repression', strength: 'alpha_1' },
        'P2': { type: 'regulated', regulator: pA, mode: 'repression', strength: 'alpha_2' }
      }
      circuit.genes = {
        'gene_1': {
          promoter: 'P1', rbs: 'beta_1', protein: pA,
          degradation: `delta_${pA.slice(-1)}`,
          mrna_degradation: `delta_m${pA.slice(-1)}`
        },
        'gene_2': {
          promoter: 'P2', rbs: 'beta_2', protein: pB,
          degradation: `delta_${pB.slice(-1)}`,
          mrna_degradation: `delta_m${pB.slice(-1)}`
        }
      }

    } else if (genes.length === 3) {
      const [pA, pB, pC] = proteinNames
      circuit.promoters = {
        'P1': { type: 'regulated', regulator: pC, mode: 'repression', strength: 'alpha_1' },
        'P2': { type: 'regulated', regulator: pA, mode: 'repression', strength: 'alpha_2' },
        'P3': { type: 'regulated', regulator: pB, mode: 'repression', strength: 'alpha_3' }
      }
      circuit.genes = {
        'gene_1': {
          promoter: 'P1', rbs: 'beta_1', protein: pA,
          degradation: `delta_${pA.slice(-1)}`,
          mrna_degradation: `delta_m${pA.slice(-1)}`
        },
        'gene_2': {
          promoter: 'P2', rbs: 'beta_2', protein: pB,
          degradation: `delta_${pB.slice(-1)}`,
          mrna_degradation: `delta_m${pB.slice(-1)}`
        },
        'gene_3': {
          promoter: 'P3', rbs: 'beta_3', protein: pC,
          degradation: `delta_${pC.slice(-1)}`,
          mrna_degradation: `delta_m${pC.slice(-1)}`
        }
      }

    } else {
      genes.forEach((g, i) => {
        const proteinName = proteinNames[i]
        circuit.promoters[`P${i + 1}`] = {
          type: 'constitutive',
          strength: `alpha_${i + 1}`
        }
        circuit.genes[`gene_${i + 1}`] = {
          promoter: `P${i + 1}`,
          rbs: `beta_${i + 1}`,
          protein: proteinName,
          degradation: `delta_${proteinName.slice(-1)}`,
          mrna_degradation: `delta_m${proteinName.slice(-1)}`
        }
      })
    }

    return circuit
  }

  const runSimulation = async () => {
    setIsSimulating(true)
    setSimulationResult(null)

    try {
      const circuitStructure = buildCircuitStructure()
      const result = await api.simulate({
        circuit_structure: circuitStructure,
        initial_conditions: {},
        config: {
          t_start: config.tStart,
          t_end: config.tEnd,
          t_points: config.tPoints,
          method: config.method
        }
      })

      setSimulationResult(result)
      renderChart(result)
    } catch (error) {
      console.error('Simulation error:', error)
    } finally {
      setIsSimulating(false)
    }
  }

  const runSteadyState = async () => {
    try {
      const circuitStructure = buildCircuitStructure()
      const result = await api.getSteadyStates({
        circuit_structure: circuitStructure,
        initial_conditions: {}
      })
      setSteadyStates(result.steady_states)
    } catch (error) {
      console.error('Steady state error:', error)
    }
  }

  const runParameterScan = async () => {
    try {
      const circuitStructure = buildCircuitStructure()
      const result = await api.parameterScan({
        circuit_structure: circuitStructure,
        initial_conditions: {},
        param_name: 'alpha_1',
        param_values: [1, 5, 10, 20, 50]
      })
      setParameterScan(result)
    } catch (error) {
      console.error('Parameter scan error:', error)
    }
  }

  const renderChart = (result) => {
    if (!chartRef.current || !result) return

    const container = chartRef.current
    const width = container.clientWidth
    const height = container.clientHeight
    const margin = { top: 20, right: 20, bottom: 40, left: 50 }

    d3.select(chartRef.current).selectAll('*').remove()

    const svg = d3.select(chartRef.current)
      .append('svg')
      .attr('width', width)
      .attr('height', height)

    const innerWidth = width - margin.left - margin.right
    const innerHeight = height - margin.top - margin.bottom

    const g = svg.append('g')
      .attr('transform', `translate(${margin.left}, ${margin.top})`)

    const timePoints = result.time_points
    const trajectories = result.species_trajectories

    const xExtent = d3.extent(timePoints)
    const xScale = d3.scaleLinear()
      .domain(xExtent)
      .range([0, innerWidth])

    const allValues = Object.values(trajectories).flat()
    const yExtent = d3.extent(allValues)
    const yScale = d3.scaleLinear()
      .domain([yExtent[0], yExtent[1] * 1.1])
      .range([innerHeight, 0])

    const xAxis = d3.axisBottom(xScale)
    const yAxis = d3.axisLeft(yScale)

    g.append('g')
      .attr('transform', `translate(0, ${innerHeight})`)
      .call(xAxis)
      .selectAll('text')
      .attr('fill', '#94a3b8')

    g.append('g')
      .call(yAxis)
      .selectAll('text')
      .attr('fill', '#94a3b8')

    g.selectAll('.domain').attr('stroke', '#475569')
    g.selectAll('.tick line').attr('stroke', '#334155')

    const colors = ['#38bdf8', '#22c55e', '#f59e0b', '#ef4444', '#a855f7', '#ec4899']
    const speciesIds = result.species_ids

    speciesIds.forEach((speciesId, i) => {
      const color = colors[i % colors.length]
      const data = timePoints.map((t, j) => ({
        x: t,
        y: trajectories[speciesId][j]
      }))

      const line = d3.line()
        .x(d => xScale(d.x))
        .y(d => yScale(d.y))
        .curve(d3.curveBasis)

      g.append('path')
        .datum(data)
        .attr('fill', 'none')
        .attr('stroke', color)
        .attr('stroke-width', 2)
        .attr('d', line)

      g.append('text')
        .attr('x', innerWidth - 10)
        .attr('y', 20 + i * 20)
        .attr('text-anchor', 'end')
        .attr('fill', color)
        .attr('font-size', '12px')
        .text(speciesId)
    })

    g.append('text')
      .attr('x', innerWidth / 2)
      .attr('y', innerHeight + 35)
      .attr('text-anchor', 'middle')
      .attr('fill', '#64748b')
      .attr('font-size', '12px')
      .text('时间 (h)')

    g.append('text')
      .attr('transform', 'rotate(-90)')
      .attr('x', -innerHeight / 2)
      .attr('y', -40)
      .attr('text-anchor', 'middle')
      .attr('fill', '#64748b')
      .attr('font-size', '12px')
      .text('浓度')
  }

  return (
    <div className="simulation-panel" style={{ flex: 1 }}>
      <div className="simulation-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`simulation-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="simulation-content">
        {activeTab === 'simulate' && (
          <div style={{ display: 'flex', gap: '24px', height: '100%' }}>
            <div style={{ width: '280px' }}>
              <h3 style={{ color: '#e2e8f0', fontSize: '1rem', marginBottom: '16px' }}>仿真配置</h3>

              <div className="form-group">
                <label className="form-label">起始时间</label>
                <input
                  type="number"
                  className="form-input"
                  value={config.tStart}
                  onChange={(e) => setConfig({ ...config, tStart: parseFloat(e.target.value) })}
                />
              </div>

              <div className="form-group">
                <label className="form-label">结束时间 (h)</label>
                <input
                  type="number"
                  className="form-input"
                  value={config.tEnd}
                  onChange={(e) => setConfig({ ...config, tEnd: parseFloat(e.target.value) })}
                />
              </div>

              <div className="form-group">
                <label className="form-label">采样点数</label>
                <input
                  type="number"
                  className="form-input"
                  value={config.tPoints}
                  onChange={(e) => setConfig({ ...config, tPoints: parseInt(e.target.value) })}
                />
              </div>

              <div className="form-group">
                <label className="form-label">求解方法</label>
                <select
                  className="form-select"
                  value={config.method}
                  onChange={(e) => setConfig({ ...config, method: e.target.value })}
                >
                  <option value="LSODA">LSODA (推荐)</option>
                  <option value="RK45">RK45</option>
                  <option value="Euler">Euler</option>
                </select>
              </div>

              <button
                className="btn btn-primary"
                style={{ width: '100%' }}
                onClick={runSimulation}
                disabled={isSimulating}
              >
                {isSimulating ? '仿真中...' : '运行仿真'}
              </button>

              {simulationResult && (
                <div style={{ marginTop: '16px', padding: '12px', background: '#334155', borderRadius: '8px' }}>
                  <div style={{ fontSize: '0.8rem', color: '#94a3b8', marginBottom: '8px' }}>仿真结果</div>
                  <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                    状态: {simulationResult.success ? '成功' : '失败'}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                    计算时间: {simulationResult.computation_time?.toFixed(3)}s
                  </div>
                  <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                    物种数: {simulationResult.species_ids?.length}
                  </div>
                </div>
              )}
            </div>

            <div style={{ flex: 1 }}>
              <div ref={chartRef} className="chart-container" style={{ height: '100%', minHeight: '280px' }} />
              {!simulationResult && !isSimulating && (
                <div className="empty-state" style={{ padding: '24px' }}>
                  <div className="empty-state-icon">📊</div>
                  <div className="empty-state-text">配置参数后运行仿真查看结果</div>
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === 'steady' && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ color: '#e2e8f0', fontSize: '1rem' }}>稳态分析</h3>
              <button className="btn btn-primary" onClick={runSteadyState}>
                计算稳态
              </button>
            </div>

            {steadyStates ? (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>物种</th>
                    <th>稳态浓度</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(steadyStates).map(([species, value]) => (
                    <tr key={species}>
                      <td>{species}</td>
                      <td>{value?.toFixed(6)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="empty-state">
                <div className="empty-state-icon">⚖️</div>
                <div className="empty-state-text">点击计算稳态分析</div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'scan' && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ color: '#e2e8f0', fontSize: '1rem' }}>参数扫描</h3>
              <button className="btn btn-primary" onClick={runParameterScan}>
                运行扫描
              </button>
            </div>

            {parameterScan ? (
              <div>
                <div style={{ color: '#94a3b8', fontSize: '0.9rem', marginBottom: '12px' }}>
                  扫描参数: {parameterScan.param_name}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '12px' }}>
                  {Object.entries(parameterScan.results || {}).map(([value, result]) => (
                    <div key={value} style={{ padding: '12px', background: '#334155', borderRadius: '8px' }}>
                      <div style={{ fontSize: '0.85rem', color: '#38bdf8', fontWeight: 'bold' }}>
                        α = {value}
                      </div>
                      <div style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '4px' }}>
                        {result.success ? '收敛' : '未收敛'}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="empty-state">
                <div className="empty-state-icon">🔬</div>
                <div className="empty-state-text">点击运行参数扫描</div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
