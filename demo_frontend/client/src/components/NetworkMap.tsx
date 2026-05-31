'use client';

import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { API_BASE_URL } from "@/config";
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
          axios.get(`${API_BASE_URL}/api/clusters`).catch(() => ({ data: [] })),
          axios.get(`${API_BASE_URL}/api/auctions`).catch(() => ({ data: [] }))
        ]);
        setClusters(clusterRes.data);
        setAuctions(auctionRes.data);
        
        clusterRes.data.forEach(async (cluster: any) => {
          try {
            const wRes = await axios.get(`${API_BASE_URL}/api/clusters/${cluster.cluster_id}/workers`);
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
        // Determine the best label for the worker
        let displayLabel = worker.model;
        if (cluster.cluster_type === 'gpu' && worker.gpu_model && worker.gpu_model !== 'Unknown-GPU') {
          displayLabel = worker.gpu_model;
        } else if (worker.cpu_model && worker.cpu_model !== 'Unknown-CPU') {
          displayLabel = worker.cpu_model;
        }

        computedNodes.push({
          id: workerId,
          label: displayLabel || 'Unknown Node',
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
      
      <div style={{ padding: '1.5rem 2rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(2, 6, 23, 0.9)', backdropFilter: 'blur(12px)', zIndex: 10, borderBottom: '1px solid var(--border-color)' }}>
        <div>
          <h3 style={{ margin: 0, fontSize: '1.25rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.75rem', color: 'var(--text-primary)' }}>
            <Globe size={20} className="text-accent-yellow" />
            Global Compute Topology
          </h3>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: '0.4rem', fontWeight: 500 }}>
            Real-time visualization of distributed clusters. <span style={{ color: 'var(--accent-yellow)' }}>Yellow rays</span> indicate active auction negotiations.
          </p>
        </div>
        
        <div style={{ display: 'flex', gap: '0.75rem' }}>
          {activeAuctionCount > 0 && (
            <div style={{ fontSize: '0.8125rem', fontWeight: 700, padding: '0.5rem 1rem', borderRadius: '0.5rem', backgroundColor: 'rgba(250, 204, 21, 0.15)', color: 'var(--accent-yellow)', display: 'flex', alignItems: 'center', gap: '0.6rem', border: '1px solid var(--accent-yellow)', boxShadow: '0 0 15px rgba(250, 204, 21, 0.2)' }}>
              <Activity size={16} className="animate-pulse" /> {activeAuctionCount} LIVE AUCTION{activeAuctionCount > 1 ? 'S' : ''}
            </div>
          )}
          <div className="btn-small" onClick={resetView} style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 700 }}>
            <Maximize size={16} /> RESET
          </div>
          <div style={{ fontSize: '0.8125rem', fontWeight: 700, padding: '0.5rem 1rem', borderRadius: '0.5rem', border: '1px solid var(--border-color)', backgroundColor: 'var(--bg-primary)', display: 'flex', alignItems: 'center', gap: '0.6rem', color: 'var(--text-primary)' }}>
            <div className="status-dot status-up" /> {activeClusters.length} ONLINE
          </div>
        </div>
      </div>

      <div style={{ position: 'absolute', bottom: '5rem', right: '2rem', display: 'flex', flexDirection: 'column', gap: '0.75rem', zIndex: 10 }}>
        <button onClick={zoomIn} className="card" style={{ padding: '0.625rem', border: '2px solid var(--border-color)', cursor: 'pointer', backgroundColor: 'rgba(15, 23, 42, 0.9)' }}><ZoomIn size={20} /></button>
        <button onClick={zoomOut} className="card" style={{ padding: '0.625rem', border: '2px solid var(--border-color)', cursor: 'pointer', backgroundColor: 'rgba(15, 23, 42, 0.9)' }}><ZoomOut size={20} /></button>
      </div>

      <div 
        style={{ flex: 1, backgroundColor: '#010409', cursor: isDraggingPan ? 'grabbing' : draggingNode ? 'grabbing' : 'grab', position: 'relative' }}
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
            <pattern id="grid" width="60" height="60" patternUnits="userSpaceOnUse">
              <path d="M 60 0 L 0 0 0 60" fill="none" stroke="rgba(250, 204, 21, 0.04)" strokeWidth="1" />
            </pattern>
            
            <filter id="glow">
              <feGaussianBlur stdDeviation="3" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>

            <filter id="yellow-glow">
              <feGaussianBlur stdDeviation="5" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Background Grid */}
          <rect x={viewBox.x - 3000} y={viewBox.y - 3000} width={viewBox.w + 6000} height={viewBox.h + 6000} fill="url(#grid)" />

          {/* Connection Lines */}
          {connections.map((conn, i) => {
            const from = computedNodes.find(n => n.id === conn.from);
            const to = computedNodes.find(n => n.id === conn.to);
            if (!from || !to) return null;
            
            return (
              <g key={i}>
                <line
                  x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke="rgba(250, 204, 21, 0.1)"
                  strokeWidth="2"
                />
                <line
                  x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke="var(--accent-yellow)"
                  strokeWidth="1.5"
                  strokeDasharray="8, 16"
                  filter="url(#glow)"
                  opacity="0.5"
                >
                  <animate attributeName="stroke-dashoffset" from="100" to="0" dur="4s" repeatCount="indefinite" />
                </line>
              </g>
            );
          })}

          {/* Live Auction Visualizations */}
          {auctions.filter(a => a.status === 'active').map((auction, idx) => {
            const from = computedNodes.find(n => n.id === 'go');
            if (!from) return null;
            
            return activeClusters.filter(c => c.cluster_type.toLowerCase() === auction.initiator_resource?.toLowerCase()).map(cluster => {
              const to = computedNodes.find(n => n.id === `cluster-${cluster.cluster_id}`);
              if (!to) return null;

              return (
                <g key={`auction-${auction.workload_id}-${cluster.cluster_id}`}>
                   <line
                     x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                     stroke="var(--accent-yellow)"
                     strokeWidth="4"
                     strokeDasharray="20, 10"
                     filter="url(#yellow-glow)"
                     opacity="0.9"
                   >
                     <animate attributeName="stroke-dashoffset" from="30" to="0" dur="0.6s" repeatCount="indefinite" />
                   </line>

                   {/* Signal Packets: Request (GO -> Cluster) */}
                   <circle r="4" fill="var(--accent-yellow)" filter="url(#glow)">
                      <animateMotion 
                        path={`M ${from.x} ${from.y} L ${to.x} ${to.y}`} 
                        dur="1.5s" 
                        repeatCount="indefinite" 
                        begin="0s"
                      />
                   </circle>

                   {/* Signal Packets: Bid (Cluster -> GO) */}
                   <circle r="3" fill="white" filter="url(#glow)">
                      <animateMotion 
                        path={`M ${to.x} ${to.y} L ${from.x} ${from.y}`} 
                        dur="2s" 
                        repeatCount="indefinite" 
                        begin="0.5s"
                      />
                   </circle>
                </g>
              );
            });
          })}

          {/* Execution Data Flow (Winner to Clusters) */}
          {auctions.filter(a => a.status === 'executed' || a.status === 'completed').slice(0, 1).map((auction) => {
            const winnerIp = auction.winner;
            if (!winnerIp) return null;

            const cluster = clusters.find(c => c.orchestrator_ip === winnerIp);
            if (!cluster) return null;

            const from = computedNodes.find(n => n.id === 'go');
            const to = computedNodes.find(n => n.id === `cluster-${cluster.cluster_id}`);
            if (!from || !to) return null;

            return (
              <g key={`execution-${auction.workload_id}`}>
                <line
                  x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke="var(--accent-green)"
                  strokeWidth="3"
                  strokeDasharray="10, 10"
                  opacity="0.8"
                >
                  <animate attributeName="stroke-dashoffset" from="20" to="0" dur="1s" repeatCount="indefinite" />
                </line>

                {/* Dispatch Packets (GO -> Winner) */}
                {[0, 0.4, 0.8].map(delay => (
                  <circle key={delay} r="5" fill="var(--accent-green)" filter="url(#glow)">
                    <animateMotion 
                      path={`M ${from.x} ${from.y} L ${to.x} ${to.y}`} 
                      dur="1.2s" 
                      repeatCount="indefinite" 
                      begin={`${delay}s`}
                    />
                  </circle>
                ))}
              </g>
            );
          })}

          {/* Node Elements */}
          {computedNodes.map(node => {
            const isActiveBidding = auctions.some(a => a.status === 'active' && a.initiator_resource?.toLowerCase() === node.clusterType?.toLowerCase());
            const isWinner = auctions.some(a => (a.status === 'executed' || a.status === 'completed' || a.status === 'active') && clusters.find(c => c.orchestrator_ip === a.winner)?.cluster_id === node.label);
            const isExecutingWorker = node.type === 'worker' && node.realStatus === 'busy';

            return (
              <g 
                key={node.id} 
                transform={`translate(${node.x}, ${node.y})`} 
                style={{ cursor: draggingNode === node.id ? 'grabbing' : 'pointer' }}
                onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
                onClick={() => handleNodeClick(node)}
              >
                
                {node.status === 'UP' && (
                  <circle r={node.type === 'go' ? 55 : 40} fill="none" stroke={node.type === 'go' ? 'var(--accent-yellow)' : node.type === 'cluster' ? 'var(--accent-green)' : 'var(--accent-orange)'} strokeWidth="1.5" opacity="0.4">
                      <animate attributeName="r" from={node.type === 'go' ? 40 : 30} to={node.type === 'go' ? 65 : 55} dur="2.5s" repeatCount="indefinite" />
                      <animate attributeName="opacity" from="0.6" to="0" dur="2.5s" repeatCount="indefinite" />
                  </circle>
                )}

                {/* Bidding Pulse */}
                {node.type === 'cluster' && isActiveBidding && (
                  <circle r={35} fill="none" stroke="var(--accent-yellow)" strokeWidth="3" opacity="0.8">
                    <animate attributeName="r" values="26;40;26" dur="1.5s" repeatCount="indefinite" />
                    <animate attributeName="opacity" values="0.8;0.2;0.8" dur="1.5s" repeatCount="indefinite" />
                  </circle>
                )}

                {/* Winner Glow */}
                {node.type === 'cluster' && isWinner && (
                  <circle r={32} fill="none" stroke="var(--accent-green)" strokeWidth="5" filter="url(#glow)">
                    <animate attributeName="opacity" values="1;0.5;1" dur="2s" repeatCount="indefinite" />
                  </circle>
                )}

                {/* Executing Worker Pulse */}
                {isExecutingWorker && (
                  <circle r={28} fill="none" stroke="var(--accent-red)" strokeWidth="3">
                    <animate attributeName="r" values="20;30;20" dur="0.8s" repeatCount="indefinite" />
                    <animate attributeName="opacity" values="1;0.3;1" dur="0.8s" repeatCount="indefinite" />
                  </circle>
                )}

              <circle
                r={node.type === 'go' ? 36 : node.type === 'cluster' ? 26 : 20}
                fill="#0d1117"
                stroke={
                  node.type === 'go' ? 'var(--accent-yellow)' : 
                  node.type === 'cluster' ? 'var(--accent-green)' : 
                  'var(--accent-orange)'
                }
                strokeWidth="2.5"
                filter="url(#glow)"
              />

              <g transform={`translate(-10, -10)`} style={{ pointerEvents: 'none' }}>
                {node.type === 'go' ? <Globe size={20} color="var(--accent-yellow)" /> :
                 node.type === 'cluster' ? <Cpu size={20} color="var(--accent-green)" /> :
                 <Server size={18} color="var(--accent-orange)" />}
              </g>

              {/* Background pill for text */}
              <rect 
                x={-70} 
                y={node.type === 'go' ? 48 : 38} 
                width={140} 
                height={24} 
                rx={12} 
                fill="#0d1117" 
                stroke="rgba(255,255,255,0.05)"
                strokeWidth="1"
                opacity={0.9}
                style={{ pointerEvents: 'none' }}
              />

              {/* Full Name Display */}
              <text
                y={node.type === 'go' ? 64 : 54}
                textAnchor="middle"
                fill="var(--text-primary)"
                fontSize={node.type === 'worker' ? "12" : "14"}
                fontWeight="800"
                fontFamily="'Inter', monospace"
                style={{ pointerEvents: 'none', userSelect: 'none', letterSpacing: '0.025em' }}
              >
                {node.label}
              </text>
            </g>
          );})}
        </svg>

        {clusters.length === 0 && (
          <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-yellow)', gap: '1.5rem', backgroundColor: 'rgba(1, 4, 9, 0.7)', backdropFilter: 'blur(8px)', pointerEvents: 'none', zIndex: 100 }}>
            <Zap size={56} className="animate-pulse" style={{ filter: 'drop-shadow(0 0 10px var(--accent-yellow))' }} />
            <p style={{ fontFamily: 'monospace', letterSpacing: '0.2em', fontSize: '1.125rem', fontWeight: 800 }}>INITIALIZING SYSTEM SCAN...</p>
          </div>
        )}
      </div>

      <div style={{ padding: '1.25rem 2rem', display: 'flex', justifyContent: 'center', gap: '2.5rem', fontSize: '0.8125rem', borderTop: '1px solid var(--border-color)', background: 'var(--bg-secondary)', fontWeight: 700, fontFamily: 'monospace', zIndex: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ width: 10, height: 10, borderRadius: '50%', backgroundColor: 'var(--accent-yellow)', boxShadow: '0 0 10px var(--accent-yellow)' }} />
          <span>MARKETPLACE</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ width: 10, height: 10, borderRadius: '50%', backgroundColor: 'var(--accent-green)', boxShadow: '0 0 10px var(--accent-green)' }} />
          <span>CLUSTER</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <div style={{ width: 10, height: 10, borderRadius: '50%', backgroundColor: 'var(--accent-orange)', boxShadow: '0 0 10px var(--accent-orange)' }} />
          <span>WORKER</span>
        </div>
        <div style={{ marginLeft: 'auto', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 500 }}>
          <MousePointer2 size={14} /> PAN & ZOOM TO EXPLORE
        </div>
      </div>

      {/* Node Details Overlay */}
      {selectedNode && (
        <div 
          className="animate-fade-in card" 
          style={{ 
            position: 'absolute', 
            bottom: '6rem', 
            left: '2rem', 
            width: '350px', 
            zIndex: 100, 
            backgroundColor: 'rgba(13, 17, 23, 0.95)', 
            backdropFilter: 'blur(16px)',
            border: '2px solid var(--accent-yellow)',
            padding: '1.5rem',
            boxShadow: '0 20px 40px rgba(0,0,0,0.6), 0 0 20px rgba(250, 204, 21, 0.1)'
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
               <div style={{ padding: '0.5rem', borderRadius: '0.5rem', backgroundColor: 'rgba(250, 204, 21, 0.1)', color: 'var(--accent-yellow)' }}>
                {selectedNode.type === 'go' ? <Globe size={18} /> :
                 selectedNode.type === 'cluster' ? <Cpu size={18} /> :
                 <Server size={18} />}
               </div>
               <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{selectedNode.type} Node</h4>
            </div>
            <button onClick={() => setSelectedNode(null)} style={{ color: 'var(--text-secondary)', fontSize: '1.25rem' }}>✕</button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ paddingBottom: '1rem', borderBottom: '1px solid var(--border-color)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.25rem', fontWeight: 700 }}>Identification</div>
              <div style={{ fontWeight: 800, fontSize: '1.125rem', color: 'var(--accent-yellow)' }}>{selectedNode.label}</div>
              <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{selectedNode.id}</div>
            </div>

            {selectedNode.rawData && (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                  <div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.25rem', fontWeight: 700 }}>Geo-Location</div>
                    <div style={{ fontSize: '0.9375rem', fontWeight: 600 }}>{selectedNode.rawData.location || 'Unknown'}</div>
                  </div>
                  <div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.25rem', fontWeight: 700 }}>Operation</div>
                    <div style={{ fontSize: '0.9375rem', color: 'var(--accent-green)', fontWeight: 700 }}>{selectedNode.rawData.status.toUpperCase()}</div>
                  </div>
                </div>

                <div>
                   <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '0.5rem', fontWeight: 700 }}>Hardware Inventory</div>
                   <div style={{ fontSize: '0.875rem', display: 'flex', flexDirection: 'column', gap: '0.5rem', backgroundColor: 'rgba(255,255,255,0.03)', padding: '0.75rem', borderRadius: '0.5rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span style={{ color: 'var(--text-secondary)' }}>CPU Cores:</span>
                        <span style={{ fontWeight: 700 }}>{selectedNode.rawData.total_cores || 'N/A'}</span>
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span style={{ color: 'var(--text-secondary)' }}>System RAM:</span>
                        <span style={{ fontWeight: 700 }}>{selectedNode.rawData.total_memory_mb ? `${(selectedNode.rawData.total_memory_mb / 1024).toFixed(1)} GB` : 'N/A'}</span>
                      </div>
                   </div>
                </div>
              </>
            )}

            {selectedNode.type === 'cluster' && (
              <div style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--accent-yellow)', backgroundColor: 'rgba(250, 204, 21, 0.1)', padding: '0.75rem', borderRadius: '0.5rem', textAlign: 'center', border: '1px solid rgba(250, 204, 21, 0.2)' }}>
                TELEMETRY FEED ACTIVE
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default NetworkMap;
