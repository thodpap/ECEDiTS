import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Zap, Cpu, Server, Globe, MousePointer2, Move, ZoomIn, ZoomOut, Maximize } from 'lucide-react';

const NetworkMap: React.FC = () => {
  const [clusters, setClusters] = useState<any[]>([]);
  const [realWorkers, setRealWorkers] = useState<Record<string, any[]>>({});
  const [viewBox, setViewBox] = useState({ x: 0, y: 0, w: 1000, h: 600 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    const fetchClusters = async () => {
      try {
        const res = await axios.get('http://localhost:4000/api/clusters');
        setClusters(res.data);
        
        res.data.forEach(async (cluster: any) => {
          try {
            const wRes = await axios.get(`http://localhost:4000/api/clusters/${cluster.cluster_id}/workers`);
            setRealWorkers(prev => ({ ...prev, [cluster.cluster_id]: wRes.data }));
          } catch (e) {
            console.error(`Failed to fetch workers for ${cluster.cluster_id}`, e);
          }
        });
      } catch (e) {
        console.error('Failed to fetch clusters', e);
      }
    };
    fetchClusters();
    const interval = setInterval(fetchClusters, 10000);
    return () => clearInterval(interval);
  }, []);

  // Node Calculation
  const nodes: any[] = [
    { id: 'go', label: 'Global Marketplace', x: 500, y: 80, type: 'go', status: 'UP' },
  ];
  const connections: any[] = [];

  const activeClusters = clusters.filter(c => c.status === 'UP');
  activeClusters.forEach((cluster, idx) => {
    const clusterX = activeClusters.length === 1 ? 500 : 200 + (idx * (600 / (activeClusters.length - 1 || 1)));
    const clusterId = `cluster-${cluster.cluster_id}`;
    
    nodes.push({
      id: clusterId,
      label: cluster.cluster_id,
      x: clusterX,
      y: 250,
      type: 'cluster',
      clusterType: cluster.cluster_type,
      status: 'UP'
    });
    
    connections.push({ from: 'go', to: clusterId });

    const workers = (realWorkers[cluster.cluster_id] || []).filter(w => w.status !== 'offline');
    workers.forEach((worker, wIdx) => {
        const workerId = `worker-${cluster.cluster_id}-${wIdx}`;
        const workerX = workers.length === 1 ? clusterX : (clusterX - 100) + (wIdx * (200 / (workers.length - 1)));
        
        nodes.push({
            id: workerId,
            label: worker.model,
            x: workerX,
            y: 420,
            type: 'worker',
            status: 'UP',
            realStatus: worker.status
        });
        connections.push({ from: clusterId, to: workerId });
    });
  });

  // Zoom / Pan Handlers
  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const zoomFactor = e.deltaY > 0 ? 1.1 : 0.9;
    const newW = viewBox.w * zoomFactor;
    const newH = viewBox.h * zoomFactor;
    
    // Zoom towards center
    const dx = (viewBox.w - newW) / 2;
    const dy = (viewBox.h - newH) / 2;

    setViewBox(prev => ({
      x: prev.x + dx,
      y: prev.y + dy,
      w: newW,
      h: newH
    }));
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    setDragStart({ x: e.clientX, y: e.clientY });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    const dx = (dragStart.x - e.clientX) * (viewBox.w / 1000);
    const dy = (dragStart.y - e.clientY) * (viewBox.h / 600);
    
    setViewBox(prev => ({ ...prev, x: prev.x + dx, y: prev.y + dy }));
    setDragStart({ x: e.clientX, y: e.clientY });
  };

  const handleMouseUp = () => setIsDragging(false);

  const resetView = () => setViewBox({ x: 0, y: 0, w: 1000, h: 600 });

  return (
    <div className="card" style={{ padding: 0, display: 'flex', flexDirection: 'column', minHeight: '600px', overflow: 'hidden', position: 'relative' }}>
      
      {/* Top Header */}
      <div style={{ padding: '1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(15, 23, 42, 0.8)', backdropFilter: 'blur(8px)', zIndex: 10, borderBottom: '1px solid var(--border-color)' }}>
        <div>
          <h3 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Globe size={18} className="text-accent-blue" />
            Distributed Topology
          </h3>
          <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
            Real-time visualization of global compute nodes.
          </p>
        </div>
        
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <div className="btn-small" onClick={resetView} style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Maximize size={14} /> Reset
          </div>
          <div style={{ fontSize: '0.75rem', padding: '0.4rem 0.75rem', borderRadius: '0.375rem', border: '1px solid var(--border-color)', backgroundColor: 'var(--bg-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div className="status-dot status-up" /> {activeClusters.length} Clusters Online
          </div>
        </div>
      </div>

      {/* Control Overlay */}
      <div style={{ position: 'absolute', bottom: '1.5rem', right: '1.5rem', display: 'flex', flexDirection: 'column', gap: '0.5rem', zIndex: 10 }}>
        <button onClick={() => handleWheel({ deltaY: -100, preventDefault: () => {} } as any)} className="card" style={{ padding: '0.5rem', border: '1px solid var(--border-color)' }}><ZoomIn size={18} /></button>
        <button onClick={() => handleWheel({ deltaY: 100, preventDefault: () => {} } as any)} className="card" style={{ padding: '0.5rem', border: '1px solid var(--border-color)' }}><ZoomOut size={18} /></button>
      </div>

      {/* SVG Canvas */}
      <div 
        style={{ flex: 1, backgroundColor: '#020617', cursor: isDragging ? 'grabbing' : 'grab', position: 'relative' }}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
      >
        <svg 
          ref={svgRef}
          width="100%" 
          height="100%" 
          viewBox={`${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`}
          preserveAspectRatio="xMidYMid meet"
        >
          <defs>
            {/* Cyber Grid Pattern */}
            <pattern id="grid" width="50" height="50" patternUnits="userSpaceOnUse">
              <path d="M 50 0 L 0 0 0 50" fill="none" stroke="rgba(56, 189, 248, 0.05)" strokeWidth="1" />
            </pattern>
            
            {/* Glow Filters */}
            <filter id="glow">
              <feGaussianBlur stdDeviation="2.5" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>

            <linearGradient id="lineGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="rgba(56, 189, 248, 0)" />
              <stop offset="50%" stopColor="var(--accent-blue)" />
              <stop offset="100%" stopColor="rgba(56, 189, 248, 0)" />
            </linearGradient>
          </defs>

          {/* Background Grid */}
          <rect x={viewBox.x - 1000} y={viewBox.y - 1000} width={viewBox.w + 2000} height={viewBox.h + 2000} fill="url(#grid)" />

          {/* Connection Lines */}
          {connections.map((conn, i) => {
            const from = nodes.find(n => n.id === conn.from);
            const to = nodes.find(n => n.id === conn.to);
            if (!from || !to) return null;
            
            return (
              <g key={i}>
                {/* Static base line */}
                <line
                  x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke="rgba(56, 189, 248, 0.1)"
                  strokeWidth="1.5"
                />
                {/* Animated "data flow" line */}
                <line
                  x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke="var(--accent-blue)"
                  strokeWidth="2"
                  strokeDasharray="10, 20"
                  filter="url(#glow)"
                  opacity="0.6"
                >
                  <animate attributeName="stroke-dashoffset" from="100" to="0" dur="3s" repeatCount="indefinite" />
                </line>
              </g>
            );
          })}

          {/* Node Elements */}
          {nodes.map(node => (
            <g key={node.id} transform={`translate(${node.x}, ${node.y})`}>
              
              {/* Outer Pulse for active nodes */}
              {node.status === 'UP' && (
                <circle r={node.type === 'go' ? 50 : 35} fill="none" stroke={node.type === 'go' ? 'var(--accent-blue)' : node.type === 'cluster' ? 'var(--accent-green)' : 'var(--accent-orange)'} strokeWidth="1" opacity="0.3">
                    <animate attributeName="r" from={node.type === 'go' ? 35 : 25} to={node.type === 'go' ? 55 : 45} dur="2s" repeatCount="indefinite" />
                    <animate attributeName="opacity" from="0.4" to="0" dur="2s" repeatCount="indefinite" />
                </circle>
              )}

              {/* Main Node Shape */}
              <circle
                r={node.type === 'go' ? 32 : node.type === 'cluster' ? 24 : 18}
                fill="#0f172a"
                stroke={
                  node.type === 'go' ? 'var(--accent-blue)' : 
                  node.type === 'cluster' ? 'var(--accent-green)' : 
                  'var(--accent-orange)'
                }
                strokeWidth="2"
                filter="url(#glow)"
              />

              {/* Inner Icon */}
              <g transform={`translate(-10, -10)`} style={{ pointerEvents: 'none' }}>
                {node.type === 'go' ? <Globe size={20} color="var(--accent-blue)" /> :
                 node.type === 'cluster' ? <Cpu size={20} color="var(--accent-green)" /> :
                 <Server size={18} color="var(--accent-orange)" />}
              </g>

              {/* Labels */}
              <text
                y={node.type === 'go' ? 55 : 45}
                textAnchor="middle"
                fill="var(--text-primary)"
                fontSize={node.type === 'worker' ? "10" : "12"}
                fontWeight="700"
                fontFamily="monospace"
              >
                {node.label.toUpperCase()}
              </text>
              
              {node.clusterType && (
                <text
                  y={60}
                  textAnchor="middle"
                  fill="var(--text-secondary)"
                  fontSize="9"
                  fontFamily="monospace"
                >
                  TYPE: {node.clusterType.toUpperCase()}
                </text>
              )}
            </g>
          ))}
        </svg>

        {/* Empty State Overlay */}
        {clusters.length === 0 && (
          <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'rgba(56, 189, 248, 0.4)', gap: '1rem', backgroundColor: 'rgba(2, 6, 23, 0.6)', backdropFilter: 'blur(4px)' }}>
            <Zap size={48} className="animate-pulse" />
            <p style={{ fontFamily: 'monospace', letterSpacing: '0.1em' }}>INITIALIZING SCAN...</p>
          </div>
        )}
      </div>

      {/* Legend Bottom Bar */}
      <div style={{ padding: '1rem', display: 'flex', justifyContent: 'center', gap: '2rem', fontSize: '0.75rem', borderTop: '1px solid var(--border-color)', background: 'var(--bg-secondary)', fontFamily: 'monospace' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: 'var(--accent-blue)', boxShadow: '0 0 8px var(--accent-blue)' }} />
          <span>MARKETPLACE</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: 'var(--accent-green)', boxShadow: '0 0 8px var(--accent-green)' }} />
          <span>ACTIVE CLUSTER</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: 'var(--accent-orange)', boxShadow: '0 0 8px var(--accent-orange)' }} />
          <span>WORKER NODE</span>
        </div>
        <div style={{ marginLeft: 'auto', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <MousePointer2 size={12} /> DRAG TO PAN / SCROLL TO ZOOM
        </div>
      </div>
    </div>
  );
};

export default NetworkMap;
