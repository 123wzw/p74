import React from 'react'

export default function DesignPanel({ circuitParts, selectedPart, onRemovePart, onSelectPart }) {
  const sortedParts = [...circuitParts].sort((a, b) => a.x - b.x)

  return (
    <div className="toolbar">
      <div className="toolbar-group">
        <span style={{ color: '#64748b', fontSize: '0.85rem', marginRight: '12px' }}>
          当前电路: {circuitParts.length} 个元件
        </span>
      </div>

      <div className="toolbar-group" style={{ flex: 1, overflowX: 'auto' }}>
        {sortedParts.map((part, index) => (
          <div
            key={part.instanceId}
            className={`toolbar-btn ${selectedPart?.instanceId === part.instanceId ? 'primary' : ''}`}
            style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '8px' }}
            onClick={() => onSelectPart(part)}
          >
            <span style={{
              background: part.type === 'promoter' ? '#7c3aed' :
                         part.type === 'rbs' ? '#0891b2' :
                         part.type === 'cds' ? '#059669' : '#dc2626',
              width: '8px',
              height: '8px',
              borderRadius: '50%'
            }} />
            {part.name}
            {index < sortedParts.length - 1 && (
              <span style={{ color: '#475569', fontSize: '12px' }}>→</span>
            )}
          </div>
        ))}
      </div>

      {selectedPart && (
        <div className="toolbar-group">
          <button
            className="toolbar-btn"
            style={{ background: '#dc2626' }}
            onClick={() => {
              onRemovePart(selectedPart.instanceId)
              onSelectPart(null)
            }}
          >
            删除
          </button>
        </div>
      )}
    </div>
  )
}
