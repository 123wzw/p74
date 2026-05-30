import React, { useEffect, useRef, useCallback } from 'react'
import * as d3 from 'd3'

const PART_COLORS = {
  promoter: '#7c3aed',
  rbs: '#0891b2',
  cds: '#059669',
  terminator: '#dc2626'
}

const PART_ICONS = {
  promoter: 'P',
  rbs: 'R',
  cds: 'G',
  terminator: 'T'
}

const DNA_Y = 150
const PART_SPACING = 90
const START_X = 120

export default function CircuitCanvas({ parts, onSelectPart, selectedPart, onPartsReorder }) {
  const svgRef = useRef(null)
  const containerRef = useRef(null)

  const ensurePositions = useCallback((partsList) => {
    const sorted = [...partsList].sort((a, b) => {
      const pa = a.position != null ? a.position : Infinity
      const pb = b.position != null ? b.position : Infinity
      if (pa !== pb) return pa - pb
      return a.x - b.x
    })
    return sorted.map((p, i) => ({ ...p, position: i }))
  }, [])

  const layoutParts = useCallback((partsList) => {
    const positioned = ensurePositions(partsList)
    const n = positioned.length
    return positioned.map((p, i) => ({
      ...p,
      x: START_X + i * PART_SPACING,
      y: DNA_Y
    }))
  }, [ensurePositions])

  const render = useCallback(() => {
    if (!svgRef.current || !containerRef.current) return

    const container = containerRef.current
    const width = container.clientWidth
    const height = container.clientHeight

    const svg = d3.select(svgRef.current)
    svg.selectAll('*').remove()
    svg.attr('width', width).attr('height', height)

    const zoom = d3.zoom()
      .scaleExtent([0.2, 3])
      .on('zoom', (event) => {
        g.attr('transform', event.transform)
      })
    svg.call(zoom)

    const g = svg.append('g')

    svg.append('rect')
      .attr('width', width)
      .attr('height', height)
      .attr('fill', 'transparent')
      .on('click', () => onSelectPart(null))

    const gridSize = 50
    const gridData = []
    for (let x = 0; x <= width; x += gridSize) {
      gridData.push({ x1: x, y1: 0, x2: x, y2: height })
    }
    for (let y = 0; y <= height; y += gridSize) {
      gridData.push({ x1: 0, y1: y, x2: width, y2: y })
    }

    g.selectAll('.grid-line')
      .data(gridData)
      .enter()
      .append('line')
      .attr('class', 'grid-line')
      .attr('x1', d => d.x1)
      .attr('y1', d => d.y1)
      .attr('x2', d => d.x2)
      .attr('y2', d => d.y2)
      .attr('stroke', '#1e293b')
      .attr('stroke-width', 0.5)

    if (parts.length === 0) {
      svg.append('text')
        .attr('x', width / 2)
        .attr('y', height / 2)
        .attr('text-anchor', 'middle')
        .attr('fill', '#475569')
        .attr('font-size', '18px')
        .text('从左侧元件库拖拽生物元件到画布')
      svg.append('text')
        .attr('x', width / 2)
        .attr('y', height / 2 + 30)
        .attr('text-anchor', 'middle')
        .attr('fill', '#334155')
        .attr('font-size', '14px')
        .text('启动子 → RBS → CDS → 终止子')
      return
    }

    const positionedParts = layoutParts(parts)
    const sorted = [...positionedParts].sort((a, b) => a.position - b.position)

    const dnaBackbone = g.append('g').attr('class', 'dna-backbone')
    const startX = sorted[0].x - 80
    const endX = sorted[sorted.length - 1].x + 80

    dnaBackbone.append('line')
      .attr('x1', startX)
      .attr('y1', DNA_Y)
      .attr('x2', endX)
      .attr('y2', DNA_Y)
      .attr('stroke', '#475569')
      .attr('stroke-width', 3)
      .attr('stroke-dasharray', '8,4')

    dnaBackbone.append('text')
      .attr('x', startX - 10)
      .attr('y', DNA_Y - 10)
      .attr('text-anchor', 'end')
      .attr('fill', '#64748b')
      .attr('font-size', '12px')
      .text("5'")

    dnaBackbone.append('text')
      .attr('x', endX + 10)
      .attr('y', DNA_Y - 10)
      .attr('text-anchor', 'start')
      .attr('fill', '#64748b')
      .attr('font-size', '12px')
      .text("3'")

    const partsGroup = g.append('g').attr('class', 'circuit-parts')

    sorted.forEach((part, index) => {
      const partG = partsGroup.append('g')
        .attr('class', 'circuit-part')
        .attr('transform', `translate(${part.x}, ${DNA_Y})`)
        .style('cursor', 'pointer')
        .on('click', (event) => {
          event.stopPropagation()
          onSelectPart(part)
        })
        .call(
          d3.drag()
            .on('start', function() {
              d3.select(this).raise()
            })
            .on('drag', function(event) {
              const newX = Math.max(50, Math.min(width - 50, event.x))
              d3.select(this).attr('transform', `translate(${newX}, ${DNA_Y})`)
            })
            .on('end', function(event) {
              const finalX = Math.max(50, Math.min(width - 50, event.x))
              let newPos = Math.round((finalX - START_X) / PART_SPACING)
              newPos = Math.max(0, Math.min(sorted.length - 1, newPos))

              if (newPos !== part.position && onPartsReorder) {
                onPartsReorder(part.instanceId, newPos)
              }
            })
        )

      const isSelected = selectedPart?.instanceId === part.instanceId
      const color = PART_COLORS[part.type] || '#64748b'
      const icon = PART_ICONS[part.type] || '?'

      if (part.type === 'promoter') {
        partG.append('path')
          .attr('d', 'M-15,-20 L-15,20 L25,0 Z')
          .attr('fill', color)
          .attr('opacity', 0.8)
          .attr('stroke', isSelected ? '#38bdf8' : 'none')
          .attr('stroke-width', isSelected ? 3 : 0)
        partG.append('text')
          .attr('x', -3)
          .attr('y', 5)
          .attr('text-anchor', 'middle')
          .attr('fill', 'white')
          .attr('font-size', '12px')
          .attr('font-weight', 'bold')
          .text(icon)

      } else if (part.type === 'rbs') {
        partG.append('ellipse')
          .attr('cx', 0)
          .attr('cy', 0)
          .attr('rx', 20)
          .attr('ry', 15)
          .attr('fill', color)
          .attr('opacity', 0.8)
          .attr('stroke', isSelected ? '#38bdf8' : 'none')
          .attr('stroke-width', isSelected ? 3 : 0)
        partG.append('text')
          .attr('x', 0)
          .attr('y', 5)
          .attr('text-anchor', 'middle')
          .attr('fill', 'white')
          .attr('font-size', '12px')
          .attr('font-weight', 'bold')
          .text(icon)

      } else if (part.type === 'cds') {
        partG.append('rect')
          .attr('x', -25)
          .attr('y', -18)
          .attr('width', 50)
          .attr('height', 36)
          .attr('rx', 4)
          .attr('fill', color)
          .attr('opacity', 0.8)
          .attr('stroke', isSelected ? '#38bdf8' : 'none')
          .attr('stroke-width', isSelected ? 3 : 0)
        partG.append('text')
          .attr('x', 0)
          .attr('y', 5)
          .attr('text-anchor', 'middle')
          .attr('fill', 'white')
          .attr('font-size', '12px')
          .attr('font-weight', 'bold')
          .text(icon)

      } else if (part.type === 'terminator') {
        partG.append('line')
          .attr('x1', -10)
          .attr('y1', -22)
          .attr('x2', -10)
          .attr('y2', 22)
          .attr('stroke', color)
          .attr('stroke-width', 4)
        partG.append('line')
          .attr('x1', 10)
          .attr('y1', -15)
          .attr('x2', 10)
          .attr('y2', 15)
          .attr('stroke', color)
          .attr('stroke-width', 4)

      } else {
        partG.append('circle')
          .attr('cx', 0)
          .attr('cy', 0)
          .attr('r', 18)
          .attr('fill', color)
          .attr('opacity', 0.8)
          .attr('stroke', isSelected ? '#38bdf8' : 'none')
          .attr('stroke-width', isSelected ? 3 : 0)
        partG.append('text')
          .attr('x', 0)
          .attr('y', 5)
          .attr('text-anchor', 'middle')
          .attr('fill', 'white')
          .attr('font-size', '12px')
          .attr('font-weight', 'bold')
          .text(icon)
      }

      partG.append('text')
        .attr('x', 0)
        .attr('y', 40)
        .attr('text-anchor', 'middle')
        .attr('fill', '#94a3b8')
        .attr('font-size', '10px')
        .text(part.name || `Part ${index + 1}`)
    })

    const defs = svg.append('defs')
    defs.append('marker')
      .attr('id', 'arrowhead')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 8)
      .attr('refY', 0)
      .attr('orient', 'auto')
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', '#475569')

    for (let i = 0; i < sorted.length - 1; i++) {
      const from = sorted[i]
      const to = sorted[i + 1]
      const midX = (from.x + to.x) / 2

      const connector = g.append('g').attr('class', 'connector')
      connector.append('path')
        .attr('d', `M${from.x + 30},${DNA_Y} L${to.x - 30},${DNA_Y}`)
        .attr('fill', 'none')
        .attr('stroke', '#475569')
        .attr('stroke-width', 2)
        .attr('marker-end', 'url(#arrowhead)')
    }

  }, [parts, selectedPart, onSelectPart, onPartsReorder, layoutParts])

  useEffect(() => {
    render()
    const handleResize = () => render()
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [render])

  return (
    <div className="circuit-canvas-container" ref={containerRef}>
      <svg ref={svgRef} className="circuit-canvas" />
    </div>
  )
}
