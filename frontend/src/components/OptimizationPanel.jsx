import React, { useState } from 'react';

export default function OptimizationPanel({ circuitParts, onOptimize }) {
  const [targetSpecies, setTargetSpecies] = useState('');
  const [targetValue, setTargetValue] = useState(1000);
  const [method, setMethod] = useState('ppo');
  const [tolerance, setTolerance] = useState(0.05);
  const [maxEpisodes, setMaxEpisodes] = useState(300);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);

  const proteins = circuitParts
    .filter(p => p.type === 'cds')
    .map(p => p.parameters?.protein || p.name);

  const buildCircuitStructure = () => {
    const genes = circuitParts.filter(p => p.type === 'cds');
    const promoters = circuitParts.filter(p => p.type === 'promoter');
    const rbsList = circuitParts.filter(p => p.type === 'rbs');
    const terminators = circuitParts.filter(p => p.type === 'terminator');

    if (genes.length === 0) return {};

    const proteinNames = genes.map(g => g.parameters?.protein || g.name || `protein_${g.id}`);
    const circuit = { promoters: {}, genes: {}, interactions: [], terminators: {} };

    promoters.forEach((p, i) => {
      circuit.promoters[`P${i + 1}`] = {
        type: p.parameters?.type || 'constitutive',
        strength: `alpha_${i + 1}`,
      };
    });

    genes.forEach((g, i) => {
      const promoter = promoters[i] ? `P${i + 1}` : `P${i + 1}`;
      const rbs = rbsList[i] ? `beta_${i + 1}` : 'beta_1';
      circuit.genes[`gene_${i + 1}`] = {
        promoter,
        rbs,
        protein: proteinNames[i] || `protein_${i + 1}`,
        degradation_rate: g.parameters?.degradation_rate || 0.1,
        translation_rate: 1.0,
      };
    });

    terminators.forEach((t, i) => {
      circuit.terminators[`T${i + 1}`] = {};
    });

    if (genes.length === 2) {
      const [pA, pB] = proteinNames;
      circuit.promoters['P1'] = { type: 'regulated', regulator: pB, mode: 'repression', strength: 'alpha_1' };
      circuit.promoters['P2'] = { type: 'regulated', regulator: pA, mode: 'repression', strength: 'alpha_2' };
      circuit.interactions = [
        { regulator: pA, target: 'gene_2', type: 'repress' },
        { regulator: pB, target: 'gene_1', type: 'repress' },
      ];
    } else if (genes.length === 3) {
      const [pA, pB, pC] = proteinNames;
      circuit.promoters['P1'] = { type: 'regulated', regulator: pC, mode: 'repression', strength: 'alpha_1' };
      circuit.promoters['P2'] = { type: 'regulated', regulator: pA, mode: 'repression', strength: 'alpha_2' };
      circuit.promoters['P3'] = { type: 'regulated', regulator: pB, mode: 'repression', strength: 'alpha_3' };
      circuit.interactions = [
        { regulator: pA, target: 'gene_2', type: 'repress' },
        { regulator: pB, target: 'gene_3', type: 'repress' },
        { regulator: pC, target: 'gene_1', type: 'repress' },
      ];
    }

    return circuit;
  };

  const handleOptimize = async () => {
    if (!targetSpecies) {
      alert('请选择目标蛋白');
      return;
    }

    setLoading(true);
    setResult(null);

    try {
      const circuitStructure = buildCircuitStructure();

      const response = await fetch('/api/optimize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          circuit_structure: circuitStructure,
          target_species: targetSpecies,
          target_value: targetValue,
          method,
          config: { tolerance, max_episodes: maxEpisodes },
        }),
      });

      const data = await response.json();
      setResult(data);
      loadHistory();

      if (data.success && onOptimize) {
        onOptimize(data.optimization);
      }
    } catch (error) {
      console.error('Optimization failed:', error);
      setResult({ success: false, error: error.message });
    } finally {
      setLoading(false);
    }
  };

  const loadHistory = async () => {
    try {
      const response = await fetch('/api/optimize/history');
      const data = await response.json();
      setHistory(data);
    } catch (error) {
      console.error('Failed to load history:', error);
    }
  };

  return (
    <div style={{
      background: '#1e1e1e',
      borderRadius: '8px',
      padding: '20px',
      border: '1px solid #333',
    }}>
      <h3 style={{ color: '#4fc3f7', marginTop: 0 }}>
        参数优化 <span style={{ fontSize: '14px', color: '#888' }}>RL Optimization</span>
      </h3>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginBottom: '16px' }}>
        <div>
          <label style={{ color: '#ccc', fontSize: '13px', display: 'block', marginBottom: '4px' }}>
            目标蛋白
          </label>
          <select
            value={targetSpecies}
            onChange={e => setTargetSpecies(e.target.value)}
            style={selectStyle}
          >
            <option value="">-- 选择 --</option>
            {proteins.map(p => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>

        <div>
          <label style={{ color: '#ccc', fontSize: '13px', display: 'block', marginBottom: '4px' }}>
            目标表达量
          </label>
          <input
            type="number"
            value={targetValue}
            onChange={e => setTargetValue(Number(e.target.value))}
            style={inputStyle}
            min={1}
          />
        </div>

        <div>
          <label style={{ color: '#ccc', fontSize: '13px', display: 'block', marginBottom: '4px' }}>
            优化算法
          </label>
          <select
            value={method}
            onChange={e => setMethod(e.target.value)}
            style={selectStyle}
          >
            <option value="ppo">PPO (Proximal Policy Optimization)</option>
            <option value="grid">Grid Search</option>
          </select>
        </div>

        <div>
          <label style={{ color: '#ccc', fontSize: '13px', display: 'block', marginBottom: '4px' }}>
            收敛容差 ({Math.round(tolerance * 100)}%)
          </label>
          <input
            type="range"
            min={0.01}
            max={0.2}
            step={0.01}
            value={tolerance}
            onChange={e => setTolerance(Number(e.target.value))}
            style={{ width: '100%' }}
          />
        </div>

        <div>
          <label style={{ color: '#ccc', fontSize: '13px', display: 'block', marginBottom: '4px' }}>
            最大回合数: {maxEpisodes}
          </label>
          <input
            type="range"
            min={50}
            max={500}
            step={10}
            value={maxEpisodes}
            onChange={e => setMaxEpisodes(Number(e.target.value))}
            style={{ width: '100%' }}
          />
        </div>
      </div>

      <button
        onClick={handleOptimize}
        disabled={loading || !targetSpecies}
        style={{
          ...buttonStyle,
          background: loading || !targetSpecies ? '#555' : '#4fc3f7',
          cursor: loading || !targetSpecies ? 'not-allowed' : 'pointer',
        }}
      >
        {loading ? '优化中...' : '开始优化'}
      </button>

      {result && (
        <div style={{ marginTop: '16px' }}>
          <div style={{
            padding: '12px',
            background: result.success ? '#1b3a1b' : '#3a1b1b',
            borderRadius: '6px',
            border: `1px solid ${result.success ? '#4caf50' : '#f44336'}`,
          }}>
            <div style={{ color: result.success ? '#4caf50' : '#f44336', fontWeight: 'bold', marginBottom: '8px' }}>
              {result.success ? '优化完成' : '优化失败'}
            </div>

            {result.success && result.optimization && (
              <div>
                <div style={{ color: '#ddd', fontSize: '13px', marginBottom: '4px' }}>
                  最优表达量: <span style={{ color: '#4fc3f7' }}>{result.optimization.best_expression?.toFixed(2)}</span>
                  (目标: {targetValue})
                </div>
                <div style={{ color: '#ddd', fontSize: '13px', marginBottom: '4px' }}>
                  误差: <span style={{ color: '#4fc3f7' }}>
                    {Math.abs(result.optimization.best_expression - targetValue).toFixed(2)}
                  </span>
                </div>
                <div style={{ color: '#ddd', fontSize: '13px', marginBottom: '8px' }}>
                  回合数: {result.optimization.total_episodes}
                </div>

                <details>
                  <summary style={{ color: '#4fc3f7', cursor: 'pointer', fontSize: '13px' }}>
                    最优参数
                  </summary>
                  <pre style={codeStyle}>
                    {JSON.stringify(result.optimization.best_parameters, null, 2)}
                  </pre>
                </details>

                <details style={{ marginTop: '8px' }}>
                  <summary style={{ color: '#4fc3f7', cursor: 'pointer', fontSize: '13px' }}>
                    收敛曲线
                  </summary>
                  <ConvergenceChart history={result.optimization.convergence_history} />
                </details>
              </div>
            )}

            {!result.success && result.error && (
              <div style={{ color: '#f44336', fontSize: '12px' }}>
                {result.error}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function ConvergenceChart({ history }) {
  if (!history || history.length === 0) return null;

  const width = 400;
  const height = 150;
  const padding = 30;

  const values = history.map(h => Math.abs(h.best_expression - h.target_value));
  const maxVal = Math.max(...values, 1);
  const minVal = Math.min(...values, 0);

  const points = history.map((h, i) => {
    const x = padding + (i / (history.length - 1)) * (width - 2 * padding);
    const error = Math.abs(h.best_expression - h.target_value);
    const y = padding + (1 - (error - minVal) / (maxVal - minVal || 1)) * (height - 2 * padding);
    return { x, y, error, episode: h.episode };
  });

  return (
    <svg width={width} height={height} style={{ background: '#2a2a2a', borderRadius: '4px' }}>
      <line x1={padding} y1={height - padding} x2={width - padding} y2={height - padding} stroke="#555" />
      <line x1={padding} y1={padding} x2={padding} y2={height - padding} stroke="#555" />

      <polyline
        fill="none"
        stroke="#4fc3f7"
        strokeWidth="2"
        points={points.map(p => `${p.x},${p.y}`).join(' ')}
      />

      <text x={padding} y={padding - 8} fill="#888" fontSize="10">误差</text>
      <text x={width - 60} y={height - 8} fill="#888" fontSize="10">回合</text>
    </svg>
  );
}

const inputStyle = {
  width: '100%',
  padding: '6px 10px',
  borderRadius: '4px',
  border: '1px solid #555',
  background: '#2a2a2a',
  color: '#fff',
  fontSize: '13px',
  boxSizing: 'border-box',
};

const selectStyle = {
  ...inputStyle,
  cursor: 'pointer',
};

const buttonStyle = {
  padding: '8px 20px',
  borderRadius: '4px',
  border: 'none',
  color: '#000',
  fontWeight: 'bold',
  fontSize: '13px',
};

const codeStyle = {
  background: '#0d0d0d',
  padding: '10px',
  borderRadius: '4px',
  color: '#4fc3f7',
  fontSize: '12px',
  maxHeight: '200px',
  overflow: 'auto',
  margin: 0,
};
