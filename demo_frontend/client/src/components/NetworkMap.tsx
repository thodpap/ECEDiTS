'use client';

import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Zap, Cpu, Server, Globe, MousePointer2, ZoomIn, ZoomOut, Maximize, Activity } from 'lucide-react';

const NetworkMap: React.FC = () => {
  const [clusters, setClusters] = useState<any[]>([]);
  const [realWorkers, setRealWorkers] = useState<Record<string, any[]>>({});
  const [auctions, setAuctions] = useState<any[]>([]);
  const [viewBox, setViewBox] = useState({ x: 0, y: 0, w: 1000, h: 600 });
  const [isDraggingPan, setIsDraggingPan] = useState(false);
  const [draggingNode, setDraggingNode] = useState<string | null>(null);
  const [nodePositions, setNodePositions] = useState<Record<string, {x: number, y: number}>>({});
  const [selectedNode, setSelectedNode] = useState<any>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [clusterRes, auctionRes] = await Promise.all([
          axios.get('http://localhost:4000/api/clusters').catch(() => ({ data: [] })),
          axios.get('http://localhost:4000/api/auctions').catch(() => ({ data: [] }))
        ]);
        setClusters(clusterRes.data);
        setAuctions(auctionRes.data);
        
        clusterRes.data.forEach(async (cluster: any) => {
          try {
            const wRes = await axios.get(`http://localhost:4000/api/clusters/${cluster.cluster_id}/workers`);
            setRealWorkers(prev => ({ ...prev, [cluster.cluster_id]: wRes.data }));
          } catch (e) {
            console.error(`Failed to fetch workers for ${cluster.cluster_id}`, e);
          }
        });
      } catch (e) {
        console.error('Failed to fetch network map data', e);
      }
    };
    fetchData();
    const interval = setInterval(fetchData, 3000); // Poll faster for live auction effect
    return () => clearInterval(interval);
  }, []);

  // Update Node Positions based on current data
  useEffect(() => {
    setNodePositions(prev => {
      const newPositions = { ...prev };
      let changed = false;

      if (!newPositions['go']) {
        newPositions['go'] = { x: 500, y: 80 };
        changed = true;
      }

      const activeClusters = clusters.filter(c => c.status === 'UP');
      activeClusters.forEach((cluster, idx) => {
        const clusterId = `cluster-${cluster.cluster_id}`;
        if (!newPositions[clusterId]) {
          const clusterX = activeClusters.length === 1 ? 500 : 200 + (idx * (600 / (activeClusters.length - 1 || 1)));
          newPositions[clusterId] = { x: clusterX, y: 250 };
          changed = true;
        }

        const workers = (realWorkers[cluster.cluster_id] || []).filter(w => w.status !== 'offline');
        workers.forEach((worker, wIdx) => {
          const workerId = `worker-${cluster.cluster_id}-${wIdx}`;
          if (!newPositions[workerId]) {
            const clusterX = newPositions[clusterId].x;
            const workerX = workers.length === 1 ? clusterX : (clusterX - 150) + (wIdx * (300 / (workers.length - 1 || 1)));
            newPositions[workerId] = { x: workerX, y: 420 };
            changed = true;
          }
        });
      });

      return changed ? newPositions : prev;
    });
  }, [clusters, realWorkers]);

  // Compute Active Nodes and Connections
  const computedNodes: any[] = [];
  const connections: any[] = [];

  if (nodePositions['go']) {
    computedNodes.push({
      id: 'go',
      label: 'Global Marketplace',
      x: nodePositions['go'].x,
      y: nodePositions['go'].y,
      type: 'go',
      status: 'UP'
    });
  }

  const activeClusters = clusters.filter(c => c.status === 'UP');
  activeClusters.forEach(cluster => {
    const clusterId = `cluster-${cluster.cluster_id}`;
    if (nodePositions[clusterId]) {
      computedNodes.push({
        id: clusterId,
        label: cluster.cluster_id,
        x: nodePositions[clusterId].x,
        y: nodePositions[clusterId].y,
        type: 'cluster',
        clusterType: cluster.cluster_type,
        status: 'UP'
      });
      connections.push({ from: 'go', to: clusterId });
    }

    const workers = (realWorkers[cluster.cluster_id] || []).filter(w => w.status !== 'offline');
    workers.forEach((worker, wIdx) => {
      const workerId = `worker-${cluster.cluster_id}-${wIdx}`;
      if (nodePositions[workerId]) {
        computedNodes.push({
          id: workerId,
          label: worker.model,
          x: nodePositions[workerId].x,
          y: nodePositions[workerId].y,
          type: 'worker',
          status: 'UP',
          realStatus: worker.status,
          rawData: worker
        });
        connections.push({ from: clusterId, to: workerId });
      }
    });
  });

  // Handlers
  const handleNodeClick = (node: any) => {
    if (!isDraggingPan && !draggingNode) {
      setSelectedNode(node);
    }
  };
  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const zoomFactor = e.deltaY > 0 ? 1.1 : 0.9;
    const newW = viewBox.w * zoomFactor;
    const newH = viewBox.h * zoomFactor;
    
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
    if ((e.target as Element).tagName === 'svg' || (e.target as Element).tagName === 'rect') {
      setIsDraggingPan(true);
    }
  };

  const handleNodeMouseDown = (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    setDraggingNode(id);
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    const svgRect = svgRef.current?.getBoundingClientRect();
    if (!svgRect) return;

    const scaleX = viewBox.w / svgRect.width;
    const scaleY = viewBox.h / svgRect.height;
    
    // Fallback if movementX/Y is zero in some synthetic events
    const dx = (e.movementX || 0) * scaleX;
    const dy = (e.movementY || 0) * scaleY;

    if (draggingNode) {
      setNodePositions(prev => {
        const node = prev[draggingNode];
        if (!node) return prev;
        return { ...prev, [draggingNode]: { x: node.x + dx, y: node.y + dy } };
      });
    } else if (isDraggingPan) {
      setViewBox(prev => ({ ...prev, x: prev.x - dx, y: prev.y - dy }));
    }
  };

  const handleMouseUp = () => {
    setIsDraggingPan(false);
    setDraggingNode(null);
  };

  const resetView = () => setViewBox({ x: 0, y: 0, w: 1000, h: 600 });
  const zoomIn = () => handleWheel({ deltaY: -100, preventDefault: () => {} } as any);
  const zoomOut = () => handleWheel({ deltaY: 100, preventDefault: () => {} } as any);

  const activeAuctionCount = auctions.filter(a => a.status === 'active').length;

  return (
    <div className="card" style={{ padding: 0, display: 'flex', flexDirection: 'column', minHeight: '600px', overflow: 'hidden', position: 'relative' }}>
      
      <div style={{ padding: '1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(15, 23, 42, 0.8)', backdropFilter: 'blur(8px)', zIndex: 10, borderBottom: '1px solid var(--border-color)' }}>
        <div>
          <h3 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Globe size={18} className="text-accent-blue" />
            Distributed Topology
          </h3>
          <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
            Real-time visualization of global compute nodes. Drag nodes to organize. Scroll to zoom.
          </p>
        </div>
        
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {activeAuctionCount > 0 && (
            <div style={{ fontSize: '0.75rem', padding: '0.4rem 0.75rem', borderRadius: '0.375rem', backgroundColor: 'rgba(251, 146, 60, 0.1)', color: 'var(--accent-orange)', display: 'flex', alignItems: 'center', gap: '0.5rem', border: '1px solid var(--accent-orange)', animation: 'pulse 2s infinite' }}>
              <Activity size={14} /> {activeAuctionCount} Live Auction{activeAuctionCount > 1 ? 's' : ''}
            </div>
          )}
          <div className="btn-small" onClick={resetView} style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Maximize size={14} /> Reset View
          </div>
          <div style={{ fontSize: '0.75rem', padding: '0.4rem 0.75rem', borderRadius: '0.375rem', border: '1px solid var(--border-color)', backgroundColor: 'var(--bg-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div className="status-dot status-up" /> {activeClusters.length} Clusters Online
          </div>
        </div>
      </div>

      <div style={{ position: 'absolute', bottom: '4rem', right: '1.5rem', display: 'flex', flexDirection: 'column', gap: '0.5rem', zIndex: 10 }}>
        <button onClick={zoomIn} className="card" style={{ padding: '0.5rem', border: '1px solid var(--border-color)', cursor: 'pointer' }}><ZoomIn size={18} /></button>
        <button onClick={zoomOut} className="card" style={{ padding: '0.5rem', border: '1px solid var(--border-color)', cursor: 'pointer' }}><ZoomOut size={18} /></button>
      </div>

      <div 
        style={{ flex: 1, backgroundColor: '#020617', cursor: isDraggingPan ? 'grabbing' : draggingNode ? 'grabbing' : 'grab', position: 'relative' }}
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
          style={{ display: 'block' }}
        >
          <defs>
            <pattern id="grid" width="50" height="50" patternUnits="userSpaceOnUse">
              <path d="M 50 0 L 0 0 0 50" fill="none" stroke="rgba(56, 189, 248, 0.05)" strokeWidth="1" />
            </pattern>
            
            <filter id="glow">
              <feGaussianBlur stdDeviation="2.5" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>

            <filter id="auction-glow">
              <feGaussianBlur stdDeviation="4" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Background Grid */}
          <rect x={viewBox.x - 2000} y={viewBox.y - 2000} width={viewBox.w + 4000} height={viewBox.h + 4000} fill="url(#grid)" />

          {/* Connection Lines */}
          {connections.map((conn, i) => {
            const from = computedNodes.find(n => n.id === conn.from);
            const to = computedNodes.find(n => n.id === conn.to);
            if (!from || !to) return null;
            
            return (
              <g key={i}>
                <line
                  x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke="rgba(56, 189, 248, 0.1)"
                  strokeWidth="1.5"
                />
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

          {/* Live Auction Visualizations */}
          {auctions.filter(a => a.status === 'active').map((auction, idx) => {
            const from = computedNodes.find(n => n.id === 'go');
            if (!from) return null;
            
            return activeClusters.map(cluster => {
              const to = computedNodes.find(n => n.id === `cluster-${cluster.cluster_id}`);
              if (!to) return null;

              return (
                <g key={`auction-${auction.workload_id}-${cluster.cluster_id}`}>
                   {/* Golden ray representing negotiation/broadcasting */}
                   <line
                     x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                     stroke="var(--accent-orange)"
                     strokeWidth="3"
                     strokeDasharray="15, 15"
                     filter="url(#auction-glow)"
                     opacity="0.8"
                   >
                     <animate attributeName="stroke-dashoffset" from="30" to="0" dur="0.8s" repeatCount="indefinite" />
                   </line>
                </g>
              );
            });
          })}

          {/* Node Elements */}
          {computedNodes.map(node => (
            <g 
              key={node.id} 
              transform={`translate(${node.x}, ${node.y})`} 
              style={{ cursor: draggingNode === node.id ? 'grabbing' : 'pointer' }}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
              onClick={() => handleNodeClick(node)}
            >
              
              {node.status === 'UP' && (
                <circle r={node.type === 'go' ? 50 : 35} fill="none" stroke={node.type === 'go' ? 'var(--accent-blue)' : node.type === 'cluster' ? 'var(--accent-green)' : 'var(--accent-orange)'} strokeWidth="1" opacity="0.3">
                    <animate attributeName="r" from={node.type === 'go' ? 35 : 25} to={node.type === 'go' ? 55 : 45} dur="2s" repeatCount="indefinite" />
                    <animate attributeName="opacity" from="0.4" to="0" dur="2s" repeatCount="indefinite" />
                </circle>
              )}

              {/* Enhanced active auction glow on Marketplace node */}
              {node.type === 'go' && activeAuctionCount > 0 && (
                <circle r={45} fill="none" stroke="var(--accent-orange)" strokeWidth="3" filter="url(#auction-glow)">
                    <animate attributeName="opacity" values="0.2;0.8;0.2" dur="1s" repeatCount="indefinite" />
                </circle>
              )}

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

              <g transform={`translate(-10, -10)`} style={{ pointerEvents: 'none' }}>
                {node.type === 'go' ? <Globe size={20} color="var(--accent-blue)" /> :
                 node.type === 'cluster' ? <Cpu size={20} color="var(--accent-green)" /> :
                 <Server size={18} color="var(--accent-orange)" />}
              </g>

              {/* Background pill for text to ensure visibility */}
              <rect 
                x={-60} 
                y={node.type === 'go' ? 42 : 32} 
                width={120} 
                height={20} 
                rx={10} 
                fill="#0f172a" 
                opacity={0.8}
                style={{ pointerEvents: 'none' }}
              />

              {/* Full Name Display */}
              <text
                y={node.type === 'go' ? 56 : 46}
                textAnchor="middle"
                fill="var(--text-primary)"
                fontSize={node.type === 'worker' ? "11" : "13"}
                fontWeight="700"
                fontFamily="monospace"
                style={{ pointerEvents: 'none', userSelect: 'none' }}
              >
                {node.label}
              </text>
              
              {node.clusterType && (
                <text
                  y={65}
                  textAnchor="middle"
                  fill="var(--text-secondary)"
                  fontSize="10"
                  fontFamily="monospace"
                  style={{ pointerEvents: 'none', userSelect: 'none' }}
                >
                  TYPE: {node.clusterType.toUpperCase()}
                </text>
              )}
            </g>
          ))}
        </svg>

        {clusters.length === 0 && (
          <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'rgba(56, 189, 248, 0.4)', gap: '1rem', backgroundColor: 'rgba(2, 6, 23, 0.6)', backdropFilter: 'blur(4px)', pointerEvents: 'none' }}>
            <Zap size={48} className="animate-pulse" />
            <p style={{ fontFamily: 'monospace', letterSpacing: '0.1em' }}>INITIALIZING SCAN...</p>
          </div>
        )}
      </div>

      <div style={{ padding: '1rem', display: 'flex', justifyContent: 'center', gap: '2rem', fontSize: '0.75rem', borderTop: '1px solid var(--border-color)', background: 'var(--bg-secondary)', fontFamily: 'monospace', zIndex: 10 }}>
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
        {activeAuctionCount > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--accent-orange)' }}>
            <div style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: 'var(--accent-orange)', animation: 'pulse 1.5s infinite' }} />
            <span>LIVE AUCTION</span>
          </div>
        )}
        <div style={{ marginLeft: 'auto', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <MousePointer2 size={12} /> DRAG NODES OR PAN / SCROLL TO ZOOM
        </div>
      </div>

      {/* Node Details Overlay */}
      {selectedNode && (
        <div 
          className="animate-fade-in card" 
          style={{ 
            position: 'absolute', 
            bottom: '5rem', 
            left: '1.5rem', 
            width: '320px', 
            zIndex: 100, 
            backgroundColor: 'rgba(15, 23, 42, 0.95)', 
            backdropFilter: 'blur(12px)',
            border: '1px solid var(--accent-blue)',
            padding: '1.25rem'
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
               {selectedNode.type === 'go' ? <Globe size={16} color="var(--accent-blue)" /> :
                selectedNode.type === 'cluster' ? <Cpu size={16} color="var(--accent-green)" /> :
                <Server size={16} color="var(--accent-orange)" />}
               <h4 style={{ margin: 0, fontSize: '0.9rem' }}>{selectedNode.type.toUpperCase()} INFO</h4>
            </div>
            <button onClick={() => setSelectedNode(null)} style={{ color: 'var(--text-secondary)' }}>✕</button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>Identity</div>
              <div style={{ fontWeight: 600 }}>{selectedNode.label}</div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{selectedNode.id}</div>
            </div>

            {selectedNode.rawData && (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                  <div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>Location</div>
                    <div style={{ fontSize: '0.85rem' }}>{selectedNode.rawData.location || 'Unknown'}</div>
                  </div>
                  <div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>Status</div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--accent-green)' }}>{selectedNode.rawData.status.toUpperCase()}</div>
                  </div>
                </div>

                <div>
                   <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>Hardware Details</div>
                   <div style={{ fontSize: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span>Cores:</span>
                        <span>{selectedNode.rawData.total_cores || 'N/A'}</span>
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span>Memory:</span>
                        <span>{selectedNode.rawData.total_memory_mb ? `${(selectedNode.rawData.total_memory_mb / 1024).toFixed(1)} GB` : 'N/A'}</span>
                      </div>
                   </div>
                </div>
              </>
            )}

            {selectedNode.type === 'cluster' && (
              <div style={{ fontSize: '0.8rem', color: 'var(--accent-blue)', backgroundColor: 'rgba(56, 189, 248, 0.1)', padding: '0.5rem', borderRadius: '0.4rem', textAlign: 'center' }}>
                Click "Live Telemetry" tab for detailed performance charts.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default NetworkMap;
