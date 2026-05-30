import React, { useState, useEffect, useRef } from 'react';
import * as d3 from 'd3';

const ROWS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'];
const COLS = Array.from({ length: 12 }, (_, i) => i + 1);

export default function PlateLayoutEditor({ circuitParts, onGenerateProtocol }) {
  const [layoutName, setLayoutName] = useState('New Layout');
  const [sources, setSources] = useState({});
  const [destinations, setDestinations] = useState({});
  const [transfers, setTransfers] = useState([]);
  const [draggedWell, setDraggedWell] = useState(null);
  const [generatedProtocol, setGeneratedProtocol] = useState('');
  const [layouts, setLayouts] = useState([]);
  const [selectedLayoutId, setSelectedLayoutId] = useState('');
  const svgRef = useRef(null);

  const availableParts = circuitParts.filter(
    p => ['promoter', 'rbs', 'cds', 'terminator'].includes(p.type)
  );

  useEffect(() => {
    loadLayouts();
  }, []);

  const loadLayouts = async () => {
    try {
      const response = await fetch('/api/plate-layouts');
      const data = await response.json();
      setLayouts(data);
    } catch (error) {
      console.error('Failed to load layouts:', error);
    }
  };

  const getWellColor = (wellId) => {
    const wellKey = `well_${wellId}`;
    if (sources[wellKey]) return '#4fc3f7';
    if (destinations[wellKey]) return '#81c784';
    return '#333';
  };

  const getWellLabel = (wellId) => {
    const wellKey = `well_${wellId}`;
    if (sources[wellKey]) return sources[wellKey].name || 'S';
    if (destinations[wellKey]) return destinations[wellKey].name || 'D';
    return '';
  };

  const handleWellClick = (wellId) => {
    const wellKey = `well_${wellId}`;

    if (sources[wellKey]) {
      const newSources = { ...sources };
      delete newSources[wellKey];
      setSources(newSources);
    } else if (destinations[wellKey]) {
      const newDests = { ...destinations };
      delete newDests[wellKey];
      setDestinations(newDests);
    } else {
      const newDests = { ...destinations };
      newDests[wellKey] = {
        type: 'reaction',
        name: `Reaction ${Object.keys(destinations).length + 1}`,
        volume: 20,
      };
      setDestinations(newDests);
    }
  };

  const assignPartToWell = (part, wellId) => {
    const wellKey = `well_${wellId}`;
    if (destinations[wellKey]) {
      delete destinations[wellKey];
    }
    const newSources = { ...sources };
    newSources[wellKey] = {
      type: part.type === 'cds' ? 'cds' : 'part',
      name: part.parameters?.protein || part.name || part.id,
      volume: 50,
      part_type: part.type,
    };
    setSources(newSources);
  };

  const handleDragStart = (e, wellId) => {
    setDraggedWell(wellId);
    e.dataTransfer.effectAllowed = 'move';
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
  };

  const handleDrop = (e, wellId) => {
    e.preventDefault();
    if (draggedWell && draggedWell !== wellId) {
      const srcKey = `well_${draggedWell}`;
      const dstKey = `well_${wellId}`;

      if (sources[srcKey]) {
        const newSources = { ...sources };
        newSources[dstKey] = sources[srcKey];
        delete newSources[srcKey];
        setSources(newSources);
      } else if (destinations[srcKey]) {
        const newDests = { ...destinations };
        newDests[dstKey] = destinations[srcKey];
        delete newDests[srcKey];
        setDestinations(newDests);
      }
    }
    setDraggedWell(null);
  };

  const handleAddSource = () => {
    const emptyWell = findEmptyWell();
    if (!emptyWell) return;
    const wellKey = `well_${emptyWell}`;
    setSources({
      ...sources,
      [wellKey]: {
        type: 'part',
        name: `Part ${Object.keys(sources).length + 1}`,
        volume: 50,
      },
    });
  };

  const findEmptyWell = () => {
    for (const row of ROWS) {
      for (const col of COLS) {
        const wellId = `${row}${col}`;
        const wellKey = `well_${wellId}`;
        if (!sources[wellKey] && !destinations[wellKey]) {
          return wellId;
        }
      }
    }
    return null;
  };

  const handleClearWell = (wellId) => {
    const wellKey = `well_${wellId}`;
    const newSources = { ...sources };
    const newDests = { ...destinations };
    delete newSources[wellKey];
    delete newDests[wellKey];
    setSources(newSources);
    setDestinations(newDests);
  };

  const handleSaveLayout = async () => {
    try {
      const layoutData = {
        sources,
        destinations,
        transfers: generateTransfers(),
      };

      const method = selectedLayoutId ? 'PUT' : 'POST';
      const url = selectedLayoutId
        ? `/api/plate-layouts/${selectedLayoutId}`
        : '/api/plate-layouts';

      const response = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: layoutName,
          plate_type: '96_wellplate',
          layout_data: layoutData,
          protocol_type: 'assembly',
        }),
      });

      const data = await response.json();
      if (method === 'POST') {
        setSelectedLayoutId(data.id);
      }
      loadLayouts();
      alert('布局保存成功!');
    } catch (error) {
      console.error('Failed to save layout:', error);
      alert('保存失败');
    }
  };

  const handleLoadLayout = async (layoutId) => {
    if (!layoutId) {
      setSelectedLayoutId('');
      setLayoutName('New Layout');
      setSources({});
      setDestinations({});
      setTransfers([]);
      return;
    }

    try {
      const response = await fetch(`/api/plate-layouts/${layoutId}`);
      const data = await response.json();
      setSelectedLayoutId(data.id);
      setLayoutName(data.name);
      const layoutData = typeof data.layout_data === 'string'
        ? JSON.parse(data.layout_data)
        : data.layout_data;
      setSources(layoutData.sources || {});
      setDestinations(layoutData.destinations || {});
      setTransfers(layoutData.transfers || []);
    } catch (error) {
      console.error('Failed to load layout:', error);
    }
  };

  const generateTransfers = () => {
    const newTransfers = [];
    Object.entries(sources).forEach(([srcKey, srcInfo]) => {
      const srcWell = srcKey.replace('well_', '');
      Object.entries(destinations).forEach(([dstKey]) => {
        const dstWell = dstKey.replace('well_', '');
        newTransfers.push({
          source: srcWell,
          destination: dstWell,
          volume: srcInfo.type === 'master_mix' ? 10 : 2,
        });
      });
    });
    return newTransfers;
  };

  const handleGenerateProtocol = async () => {
    try {
      const generated = generateTransfers();
      const layoutData = {
        sources,
        destinations,
        transfers: generated,
      };

      let protocol;

      if (selectedLayoutId) {
        const response = await fetch(`/api/plate-layouts/${selectedLayoutId}/generate-protocol`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            circuit_design: { name: layoutName },
          }),
        });
        const data = await response.json();
        if (data.success) {
          protocol = data.protocol;
        }
      } else {
        const response = await fetch('/api/opentrons/generate-custom', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ layout_data: layoutData }),
        });
        const data = await response.json();
        if (data.success) {
          protocol = data.protocol;
        }
      }

      if (protocol) {
        setGeneratedProtocol(protocol);
        if (onGenerateProtocol) {
          onGenerateProtocol(protocol);
        }
      }
    } catch (error) {
      console.error('Failed to generate protocol:', error);
      const layoutData = { sources, destinations, transfers: generateTransfers() };
      const fallback = generateFallbackProtocol(layoutData);
      setGeneratedProtocol(fallback);
    }
  };

  const generateFallbackProtocol = (layoutData) => {
    const srcs = layoutData.sources || {};
    const dsts = layoutData.destinations || {};
    const xfers = layoutData.transfers || [];

    let proto = `"""
Custom Plate Layout Protocol - Generated
Sources: ${Object.keys(srcs).length}, Destinations: ${Object.keys(dsts).length}
"""
from opentrons import protocol_api

metadata = {
    "protocolName": "${layoutName}",
    "apiLevel": "2.14",
}

def run(protocol: protocol_api.ProtocolContext):
    source_plate = protocol.load_labware("nest_96_wellplate_200ul_flat", 1)
    dest_plate = protocol.load_labware("nest_96_wellplate_200ul_flat", 2)
    tiprack = protocol.load_labware("opentrons_96_tiprack_20ul", 3)
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[tiprack])

`;
    xfers.forEach((t, i) => {
      const src = t.source.replace('well_', '');
      const dst = t.destination.replace('well_', '');
      proto += `    # Transfer ${t.volume}uL from ${src} to ${dst}\n`;
      proto += `    p20.transfer(${t.volume}, source_plate["${src}"], dest_plate["${dst}"])\n`;
    });
    proto += `    protocol.comment("Complete!")\n`;
    return proto;
  };

  const handleDownloadProtocol = () => {
    const blob = new Blob([generatedProtocol], { type: 'text/x-python' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${layoutName}_protocol.py`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div style={{
      background: '#1e1e1e',
      borderRadius: '8px',
      padding: '20px',
      border: '1px solid #333',
    }}>
      <h3 style={{ color: '#4fc3f7', marginTop: 0 }}>
        板位布局 <span style={{ fontSize: '14px', color: '#888' }}>Plate Layout Editor</span>
      </h3>

      <div style={{ marginBottom: '16px', display: 'flex', gap: '10px', alignItems: 'center' }}>
        <input
          value={layoutName}
          onChange={e => setLayoutName(e.target.value)}
          placeholder="布局名称"
          style={{ ...inputStyle, flex: 1 }}
        />
        <select
          value={selectedLayoutId}
          onChange={e => handleLoadLayout(e.target.value)}
          style={selectStyle}
        >
          <option value="">-- 加载已有布局 --</option>
          {layouts.map(l => (
            <option key={l.id} value={l.id}>{l.name}</option>
          ))}
        </select>
      </div>

      <div style={{ marginBottom: '16px', padding: '12px', background: '#2a2a2a', borderRadius: '6px' }}>
        <div style={{ color: '#aaa', fontSize: '12px', marginBottom: '8px' }}>
          可用元件 - 点击孔位分配
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
          {availableParts.map(part => {
            const assigned = Object.values(sources).some(
              s => s.name === (part.parameters?.protein || part.name)
            );
            return (
              <div
                key={part.instanceId}
                onClick={() => {
                  const emptyWell = findEmptyWell();
                  if (emptyWell && !assigned) {
                    assignPartToWell(part, emptyWell);
                  }
                }}
                style={{
                  padding: '6px 10px',
                  background: assigned ? '#3a5a3a' : '#333',
                  borderRadius: '4px',
                  fontSize: '12px',
                  color: assigned ? '#81c784' : '#ccc',
                  cursor: assigned ? 'default' : 'pointer',
                  opacity: assigned ? 0.5 : 1,
                }}
              >
                {part.parameters?.protein || part.name || part.id}
                <span style={{ color: '#666', marginLeft: '4px' }}>[{part.type}]</span>
              </div>
            );
          })}
        </div>
      </div>

      <div style={{ marginBottom: '12px', display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
        <button onClick={handleAddSource} style={smallBtnStyle}>+ 添加孔</button>
        <button onClick={handleSaveLayout} style={{ ...smallBtnStyle, background: '#4caf50' }}>
          保存布局
        </button>
        <button onClick={handleGenerateProtocol} style={{ ...smallBtnStyle, background: '#4fc3f7' }}>
          生成协议
        </button>
        {generatedProtocol && (
          <button onClick={handleDownloadProtocol} style={smallBtnStyle}>
            下载协议
          </button>
        )}
        <div style={{ display: 'flex', gap: '16px', marginLeft: 'auto', fontSize: '12px' }}>
          <span><span style={{ ...colorDot, background: '#4fc3f7' }}></span> 源孔</span>
          <span><span style={{ ...colorDot, background: '#81c784' }}></span> 目的孔</span>
        </div>
      </div>

      <svg
        ref={svgRef}
        width={520}
        height={380}
        style={{ background: '#2a2a2a', borderRadius: '6px' }}
      >
        {COLS.map((col, colIdx) => (
          <text
            key={`col-${col}`}
            x={60 + colIdx * 38}
            y={20}
            fill="#666"
            fontSize="11"
            textAnchor="middle"
          >
            {col}
          </text>
        ))}

        {ROWS.map((row, rowIdx) => (
          <text
            key={`row-${row}`}
            x={40}
            y={55 + rowIdx * 40}
            fill="#666"
            fontSize="12"
            textAnchor="middle"
          >
            {row}
          </text>
        ))}

        {ROWS.map((row, rowIdx) =>
          COLS.map((col, colIdx) => {
            const wellId = `${row}${col}`;
            const cx = 60 + colIdx * 38;
            const cy = 50 + rowIdx * 40;
            const isSource = sources[`well_${wellId}`];
            const isDest = destinations[`well_${wellId}`];
            const fill = isSource ? '#4fc3f7' : isDest ? '#81c784' : '#3a3a3a';

            return (
              <g key={wellId}>
                <circle
                  cx={cx}
                  cy={cy}
                  r={14}
                  fill={fill}
                  stroke={draggedWell === wellId ? '#ff0' : '#555'}
                  strokeWidth={draggedWell === wellId ? 2 : 1}
                  style={{ cursor: 'pointer' }}
                  onClick={() => handleWellClick(wellId)}
                  draggable={isSource || isDest}
                  onDragStart={(e) => handleDragStart(e, wellId)}
                  onDragOver={handleDragOver}
                  onDrop={(e) => handleDrop(e, wellId)}
                />
                {(isSource || isDest) && (
                  <text
                    x={cx}
                    y={cy + 4}
                    fill="#fff"
                    fontSize="9"
                    textAnchor="middle"
                    pointerEvents="none"
                  >
                    {(isSource ? isSource.name : isDest.name).substring(0, 6)}
                  </text>
                )}
              </g>
            );
          })
        )}
      </svg>

      <div style={{ marginTop: '12px', display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
        <div style={{ flex: 1, minWidth: '200px' }}>
          <div style={{ color: '#4fc3f7', fontSize: '13px', marginBottom: '4px' }}>
            源孔 ({Object.keys(sources).length})
          </div>
          <div style={{ background: '#0d0d0d', padding: '8px', borderRadius: '4px', maxHeight: '150px', overflow: 'auto' }}>
            {Object.entries(sources).map(([key, info]) => (
              <div key={key} style={{ fontSize: '11px', color: '#aaa', padding: '2px 0', display: 'flex', justifyContent: 'space-between' }}>
                <span>{key.replace('well_', '')}: {info.name}</span>
                <span onClick={() => handleClearWell(key.replace('well_', ''))} style={{ color: '#f44336', cursor: 'pointer' }}>x</span>
              </div>
            ))}
            {Object.keys(sources).length === 0 && <span style={{ color: '#555', fontSize: '11px' }}>无</span>}
          </div>
        </div>

        <div style={{ flex: 1, minWidth: '200px' }}>
          <div style={{ color: '#81c784', fontSize: '13px', marginBottom: '4px' }}>
            目的孔 ({Object.keys(destinations).length})
          </div>
          <div style={{ background: '#0d0d0d', padding: '8px', borderRadius: '4px', maxHeight: '150px', overflow: 'auto' }}>
            {Object.entries(destinations).map(([key, info]) => (
              <div key={key} style={{ fontSize: '11px', color: '#aaa', padding: '2px 0', display: 'flex', justifyContent: 'space-between' }}>
                <span>{key.replace('well_', '')}: {info.name}</span>
                <span onClick={() => handleClearWell(key.replace('well_', ''))} style={{ color: '#f44336', cursor: 'pointer' }}>x</span>
              </div>
            ))}
            {Object.keys(destinations).length === 0 && <span style={{ color: '#555', fontSize: '11px' }}>无</span>}
          </div>
        </div>
      </div>

      {generatedProtocol && (
        <div style={{ marginTop: '16px' }}>
          <div style={{ color: '#4fc3f7', fontSize: '13px', marginBottom: '8px' }}>
            生成的协议脚本
          </div>
          <pre style={codeStyle}>{generatedProtocol}</pre>
        </div>
      )}
    </div>
  );
}

const inputStyle = {
  padding: '6px 10px',
  borderRadius: '4px',
  border: '1px solid #555',
  background: '#2a2a2a',
  color: '#fff',
  fontSize: '13px',
};

const selectStyle = {
  ...inputStyle,
  cursor: 'pointer',
  minWidth: '180px',
};

const smallBtnStyle = {
  padding: '6px 12px',
  borderRadius: '4px',
  border: 'none',
  background: '#555',
  color: '#fff',
  fontSize: '12px',
  cursor: 'pointer',
};

const codeStyle = {
  background: '#0d0d0d',
  padding: '12px',
  borderRadius: '4px',
  color: '#4fc3f7',
  fontSize: '11px',
  maxHeight: '300px',
  overflow: 'auto',
  margin: 0,
};

const colorDot = {
  display: 'inline-block',
  width: '10px',
  height: '10px',
  borderRadius: '50%',
  marginRight: '4px',
  verticalAlign: 'middle',
};
