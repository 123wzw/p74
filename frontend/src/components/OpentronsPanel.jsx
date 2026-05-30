import React, { useState, useEffect } from 'react'
import { api } from '../services/api.js'

export default function OpentronsPanel({ circuitParts }) {
  const [protocolType, setProtocolType] = useState('assembly')
  const [robotIp, setRobotIp] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [generatedProtocol, setGeneratedProtocol] = useState('')
  const [jobs, setJobs] = useState([])
  const [robotStatus, setRobotStatus] = useState(null)

  useEffect(() => {
    loadJobs()
  }, [])

  const loadJobs = async () => {
    try {
      const data = await api.getOpentronsJobs()
      setJobs(data)
    } catch (error) {
      console.error('Failed to load jobs:', error)
    }
  }

  const generateProtocol = async () => {
    try {
      const result = await api.generateOpentronsProtocol({
        protocol_type: protocolType,
        circuit_design: {
          name: 'Custom Circuit',
          parts: circuitParts.map(p => ({
            name: p.name,
            type: p.type,
            sequence: p.sequence
          }))
        }
      })
      setGeneratedProtocol(result.protocol)
      loadJobs()
    } catch (error) {
      console.error('Failed to generate protocol:', error)
      alert('生成协议失败: ' + error.message)
    }
  }

  const checkRobot = async () => {
    if (!robotIp) {
      alert('请输入机器人IP地址')
      return
    }

    try {
      const result = await api.checkRobotHealth({
        robot_ip: robotIp,
        api_key: apiKey
      })
      setRobotStatus(result)
    } catch (error) {
      console.error('Failed to check robot:', error)
      alert('连接机器人失败: ' + error.message)
    }
  }

  const downloadProtocol = (jobId) => {
    window.open(`/api/opentrons/jobs/${jobId}/download`, '_blank')
  }

  return (
    <div className="workspace" style={{ padding: '24px' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px', maxWidth: '1200px', width: '100%' }}>
        <div>
          <h2 style={{ color: '#e2e8f0', fontSize: '1.25rem', marginBottom: '16px' }}>
            🤖 Opentrons 液体处理机器人
          </h2>

          <div className="sidebar-section">
            <div className="sidebar-title">协议生成</div>

            <div className="form-group">
              <label className="form-label">协议类型</label>
              <select
                className="form-select"
                value={protocolType}
                onChange={(e) => setProtocolType(e.target.value)}
              >
                <option value="assembly">DNA组装</option>
                <option value="transformation">转化</option>
                <option value="golden_gate">Golden Gate</option>
              </select>
            </div>

            <button className="btn btn-primary" onClick={generateProtocol} style={{ width: '100%' }}>
              生成移液指令
            </button>

            {generatedProtocol && (
              <div style={{ marginTop: '16px' }}>
                <div style={{ color: '#22c55e', fontSize: '0.85rem', marginBottom: '8px' }}>
                  ✓ 协议已生成
                </div>
                <textarea
                  className="form-input"
                  style={{ height: '200px', fontFamily: 'monospace', fontSize: '0.8rem' }}
                  value={generatedProtocol}
                  readOnly
                />
              </div>
            )}
          </div>

          <div className="sidebar-section">
            <div className="sidebar-title">机器人连接</div>

            <div className="form-group">
              <label className="form-label">机器人 IP</label>
              <input
                type="text"
                className="form-input"
                placeholder="192.168.1.100"
                value={robotIp}
                onChange={(e) => setRobotIp(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">API Key (可选)</label>
              <input
                type="password"
                className="form-input"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
              />
            </div>

            <button className="btn btn-secondary" onClick={checkRobot} style={{ width: '100%' }}>
              检查连接
            </button>

            {robotStatus && (
              <div style={{
                marginTop: '12px',
                padding: '12px',
                background: robotStatus.status === 'ok' ? '#052e16' : '#450a0a',
                borderRadius: '8px',
                fontSize: '0.85rem',
                color: robotStatus.status === 'ok' ? '#22c55e' : '#ef4444'
              }}>
                状态: {robotStatus.status}
              </div>
            )}
          </div>
        </div>

        <div>
          <h3 style={{ color: '#e2e8f0', fontSize: '1.1rem', marginBottom: '16px' }}>作业历史</h3>

          {jobs.length === 0 ? (
            <div className="empty-state">
              <div className="empty-state-icon">📋</div>
              <div className="empty-state-text">暂无作业记录</div>
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>作业名称</th>
                  <th>状态</th>
                  <th>创建时间</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map(job => (
                  <tr key={job.id}>
                    <td>{job.job_name}</td>
                    <td>
                      <span className={`badge badge-${job.job_status === 'completed' ? 'success' : job.job_status === 'failed' ? 'danger' : 'info'}`}>
                        {job.job_status}
                      </span>
                    </td>
                    <td style={{ fontSize: '0.8rem', color: '#64748b' }}>
                      {new Date(job.created_at).toLocaleString()}
                    </td>
                    <td>
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '4px 10px', fontSize: '0.75rem' }}
                        onClick={() => downloadProtocol(job.id)}
                      >
                        下载
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <div style={{ marginTop: '32px', padding: '16px', background: '#1e293b', borderRadius: '8px' }}>
            <h4 style={{ color: '#e2e8f0', fontSize: '0.95rem', marginBottom: '12px' }}>使用说明</h4>
            <ul style={{ color: '#94a3b8', fontSize: '0.85rem', lineHeight: '1.8', paddingLeft: '20px' }}>
              <li>选择协议类型并生成移液指令</li>
              <li>下载生成的 Python 协议文件</li>
              <li>将协议上传到 Opentrons App 或通过 API 连接</li>
              <li>仿真通过的设计可直接生成对应指令</li>
              <li>确保机器人已连接到同一网络</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
