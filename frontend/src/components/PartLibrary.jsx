import React, { useState, useEffect } from 'react'
import { api } from '../services/api.js'

const PART_TYPES = [
  { id: 'promoter', label: '启动子', color: '#7c3aed' },
  { id: 'rbs', label: 'RBS', color: '#0891b2' },
  { id: 'cds', label: 'CDS/基因', color: '#059669' },
  { id: 'terminator', label: '终止子', color: '#dc2626' }
]

export default function PartLibrary({ onAddPart, fullView = false }) {
  const [parts, setParts] = useState([])
  const [filterType, setFilterType] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadParts()
  }, [filterType])

  const loadParts = async () => {
    setLoading(true)
    try {
      const params = {}
      if (filterType) params.type = filterType
      if (searchTerm) params.search = searchTerm

      const data = await api.getParts(params)
      setParts(data)
    } catch (error) {
      console.error('Failed to load parts:', error)
      setParts(getDefaultParts())
    } finally {
      setLoading(false)
    }
  }

  const getDefaultParts = () => [
    { id: 1, name: 'BBa_J23100', type: 'promoter', description: '组成型强启动子', sequence: 'TTGACAATTAATCATCGGCTCGTATAATGTGTGGAATTGTGAGCGGATAACAATTTCACACAGGAAACAGCTATGACCATGATTACGAATTC', length: 91 },
    { id: 2, name: 'BBa_J23101', type: 'promoter', description: '组成型中等强度启动子', sequence: 'TTATGACAACTTGACGGCTACATCATTCACTTTTTCTTCACAATCGCTGTGACGGCTCTCGACGCTAACCTGGTGATGCGATTTGATTAAACTT', length: 92 },
    { id: 3, name: 'BBa_B0034', type: 'rbs', description: '强核糖体结合位点', sequence: 'AAAGAGGAGAAA', length: 12 },
    { id: 4, name: 'BBa_B0030', type: 'rbs', description: '中等强度RBS', sequence: 'AAAGGGAGGGGA', length: 12 },
    { id: 5, name: 'BBa_E0040', type: 'cds', description: 'EGFP荧光报告蛋白', sequence: 'ATGGCTAGCAAAGGAGAAGAACTTTTCACTGGAGTTGTCCCAATTCTTGTTGAATTAGATGGTGATGTTAATGGGCACAAATTTTCTGTCAGTGGAGAGGGTGAAGGTGATGCTACATACGGAAAGCTTACCCTTAAATTTATTTGCACTACTGGAAAACTACCTGTTCCATGGCCAACACTTGTCACTACTTTCTCTTATGGTGTTCAATGCTTTTCCCGTTATCCGGATCATATGAAACGGCATGACTTTTTCAAGAGTGCCATGCCCGAAGGTTATGTACAGGAAAGAACTATATTTTTCAAAGATGACGGGAACTACAAGACACGTGCTGAAGTCAAGTTTGAAGGTGATACCCTTGTTAATAGAATCGAGTTAAAAGGTATTGATTTTAAAGAAGATGGAAACATTCTCGGACACAAACTCGAGTACAACTATAACTCACACAATGTATACATCACGGCAGACAAACAAAAGAATGGAATCAAAGCTAACTTCAAAATTCGCCACAACATTGGAAGATGGTTCCGTTCAACTAGCAGACCATTATCAACAAAATACTCCAATTGGCGATGGCCCTGTCCTTTTACCAGACAACCATTACCTGTCGACACAATCTGTCCTTTCGAAAGATCCCAACGAAAAGCGTGACCACATGGTCCTTCTTGAGTTTGTAACTGCTGCTGGGATTACACATGGCATGGATGAGCTCTACAAATAA', length: 720 },
    { id: 6, name: 'BBa_B0015', type: 'terminator', description: '强转录终止子', sequence: 'CCAGGCATCAAATAAAACGAAAGGCTCAGTCGAAAGACTGGGCCTTTCGTTTTATCTGTTGTTTGTCGGTGAACGCTCTCTACTAGAGTCACACTGGCTCACCTTCGGGTGGGCCTTTCTGCGTTTATA', length: 129 }
  ]

  const handleDragStart = (e, part) => {
    e.dataTransfer.setData('application/json', JSON.stringify(part))
    e.dataTransfer.effectAllowed = 'copy'
  }

  const handleClick = (part) => {
    onAddPart(part)
  }

  const filteredParts = parts.filter(part => {
    if (filterType && part.type !== filterType) return false
    if (searchTerm && !part.name.toLowerCase().includes(searchTerm.toLowerCase()) &&
        !(part.description && part.description.toLowerCase().includes(searchTerm.toLowerCase()))) return false
    return true
  })

  return (
    <div>
      <div className="sidebar-section">
        <div className="sidebar-title">元件库</div>

        {!fullView && (
          <p style={{ fontSize: '0.8rem', color: '#64748b', marginBottom: '12px' }}>
            点击或拖拽元件到画布
          </p>
        )}

        <input
          type="text"
          className="form-input"
          placeholder="搜索元件..."
          value={searchTerm}
          onChange={(e) => {
            setSearchTerm(e.target.value)
            loadParts()
          }}
          style={{ marginBottom: '12px' }}
        />

        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '16px' }}>
          <button
            className={`btn ${filterType === '' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ padding: '4px 10px', fontSize: '0.75rem' }}
            onClick={() => setFilterType('')}
          >
            全部
          </button>
          {PART_TYPES.map(type => (
            <button
              key={type.id}
              className={`btn ${filterType === type.id ? 'btn-primary' : 'btn-secondary'}`}
              style={{ padding: '4px 10px', fontSize: '0.75rem', background: filterType === type.id ? type.color : undefined }}
              onClick={() => setFilterType(type.id)}
            >
              {type.label}
            </button>
          ))}
        </div>
      </div>

      <div className="sidebar-section">
        {loading ? (
          <div className="empty-state">
            <div className="empty-state-text">加载中...</div>
          </div>
        ) : filteredParts.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">📦</div>
            <div className="empty-state-text">没有找到元件</div>
          </div>
        ) : (
          filteredParts.map(part => (
            <div
              key={part.id}
              className="part-item"
              draggable
              onDragStart={(e) => handleDragStart(e, part)}
              onClick={() => handleClick(part)}
            >
              <span className={`part-type-badge ${part.type}`}>
                {PART_TYPES.find(t => t.id === part.type)?.label || part.type}
              </span>
              <div className="part-name">{part.name}</div>
              <div className="part-description">{part.description || '暂无描述'}</div>
              <div style={{ fontSize: '0.7rem', color: '#64748b', marginTop: '4px' }}>
                长度: {part.length} bp
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
