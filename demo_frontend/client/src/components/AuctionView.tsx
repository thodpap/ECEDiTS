import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Auction, OrchestratorLog } from '../types';
import { Terminal, MessageSquare, History, PlayCircle, Cpu, Zap, Activity, ShieldCheck, ChevronRight, X } from 'lucide-react';

const AuctionView: React.FC = () => {
  const [auctions, setAuctions] = useState<Auction[]>([]);
  const [logs, setLogs] = useState<OrchestratorLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedAuction, setSelectedAuction] = useState<string | null>(null);
  const [bids, setBids] = useState<any[]>([]);
  const logEndRef = useRef<HTMLDivElement>(null);

  const [form, setForm] = useState({
    type: 'cpu',
    model: 'Intel Xeon Gold',
    time: '300',
    ip: '10.0.0.5'
  });

  const handleInitiateAuction = async (e: React.FormEvent) => {
    e.preventDefault();
    const workloadId = `demo-${Math.floor(Math.random() * 10000)}`;

    try {
      await axios.get(`http://localhost:4000/api/start-auction`, {
        params: {
          workload_id: workloadId,
          cpu_name: form.model,
          time: form.time,
          ip: form.ip,
          workload_type: form.type
        }
      });
      fetchData();
    } catch (e: any) {
      console.error('Failed to start auction', e);
      const detail = e.response?.data?.details || e.message;
      alert(`Failed to start auction: ${detail}`);
    }
  };

  const fetchData = async () => {
    try {
      const [auctionRes, logRes] = await Promise.all([
        axios.get('http://localhost:4000/api/auctions'),
        axios.get('http://localhost:4000/api/logs')
      ]);
      setAuctions(auctionRes.data);
      setLogs(logRes.data.reverse()); // Show newest at bottom for terminal feel
    } catch (e) {
      console.error('Failed to fetch data', e);
    } finally {
      setLoading(false);
    }
  };

  const fetchBids = async (id: string) => {
    try {
      const res = await axios.get(`http://localhost:4000/api/bids/${id}`);
      setBids(res.data);
      setSelectedAuction(id);
    } catch (e) {
      console.error('Failed to fetch bids', e);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  return (
    <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: '2rem' }}>
        
        {/* Left Column: Marketplace */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
          
          {/* Main Auction Table Card */}
          <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ padding: '1.5rem', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <div style={{ padding: '0.5rem', borderRadius: '0.5rem', backgroundColor: 'rgba(56, 189, 248, 0.1)', color: 'var(--accent-blue)' }}>
                  <History size={20} />
                </div>
                <h3 style={{ fontSize: '1.125rem', fontWeight: 600 }}>Active Marketplace</h3>
              </div>
              <Activity size={18} className="text-accent-green" />
            </div>

            <div style={{ overflowX: 'auto' }}>
              <table className="table-modern">
                <thead>
                  <tr>
                    <th>Workload ID</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Winning Bid</th>
                    <th>Provider</th>
                    <th style={{ textAlign: 'right' }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {auctions.map(a => (
                    <tr key={a.workload_id} style={{ 
                      backgroundColor: selectedAuction === a.workload_id ? 'rgba(56, 189, 248, 0.03)' : 'transparent',
                      transition: 'background-color 0.2s'
                    }}>
                      <td style={{ fontWeight: 600, color: 'var(--accent-blue)' }}>{a.workload_id}</td>
                      <td>
                         <span className="badge" style={{ 
                           backgroundColor: a.resource_type === 'gpu' ? 'rgba(251, 146, 60, 0.1)' : 'rgba(56, 189, 248, 0.1)', 
                           color: a.resource_type === 'gpu' ? 'var(--accent-orange)' : 'var(--accent-blue)',
                           border: '1px solid currentColor'
                         }}>
                           {a.resource_type?.toUpperCase()}
                         </span>
                      </td>
                      <td>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', fontSize: '0.875rem' }}>
                          <span className="status-dot" style={{ 
                            backgroundColor: a.status === 'active' ? 'var(--accent-green)' : 'var(--text-secondary)',
                            boxShadow: a.status === 'active' ? '0 0 8px var(--accent-green)' : 'none'
                          }} />
                          {a.status.charAt(0).toUpperCase() + a.status.slice(1)}
                        </span>
                      </td>
                      <td style={{ fontFamily: 'monospace', fontWeight: 600 }}>
                        {a.final_price ? (
                          <span style={{ color: 'var(--accent-green)' }}>{a.final_price} EC</span>
                        ) : '--'}
                      </td>
                      <td style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                        {a.winner ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                            <ShieldCheck size={14} className="text-accent-green" />
                            {a.winner}
                          </div>
                        ) : 'Negotiating...'}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        <button 
                          onClick={() => fetchBids(a.workload_id)}
                          className="btn-small"
                        >
                          View Bids
                        </button>
                      </td>
                    </tr>
                  ))}
                  {auctions.length === 0 && (
                    <tr>
                      <td colSpan={6} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-secondary)' }}>
                        No auctions found in the marketplace.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Bids Breakdown (if selected) */}
          {selectedAuction && (
            <div className="card animate-fade-in" style={{ borderColor: 'var(--accent-blue)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
                <h4 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Zap size={18} className="text-accent-blue" />
                  Bids for <span className="text-accent-blue">{selectedAuction}</span>
                </h4>
                <button onClick={() => setSelectedAuction(null)} className="btn-small" style={{ padding: '0.25rem' }}>
                  <X size={16} />
                </button>
              </div>
              
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1rem' }}>
                {bids.length === 0 ? (
                  <p style={{ gridColumn: '1/-1', textAlign: 'center', padding: '2rem', color: 'var(--text-secondary)' }}>
                    Waiting for clusters to submit bids via blockchain...
                  </p>
                ) : (
                  bids.map((b, i) => (
                    <div key={i} className="card" style={{ padding: '1rem', backgroundColor: 'var(--bg-primary)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                        <div style={{ fontWeight: 600, fontSize: '0.9375rem' }}>{b.bidder_ip}</div>
                        <div style={{ color: 'var(--accent-green)', fontWeight: 700, fontSize: '1rem' }}>{b.price} EC</div>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span>Hardware:</span>
                          <span style={{ color: 'var(--text-primary)' }}>{b.cpu_model.split('::')[1]}</span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span>Est. Power:</span>
                          <span style={{ color: 'var(--text-primary)' }}>{b.expected_kW} kW</span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span>Est. Time:</span>
                          <span style={{ color: 'var(--text-primary)' }}>{b.expected_time}s</span>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right Column: Controls */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          
          {/* Auction Control Panel */}
          <div className="card" style={{ border: '1px solid var(--accent-blue)', backgroundColor: 'rgba(56, 189, 248, 0.02)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', marginBottom: '1.25rem' }}>
               <PlayCircle size={20} className="text-accent-blue" />
               <h3 style={{ margin: 0, fontSize: '1.125rem' }}>Launch Workload</h3>
            </div>
            
            <form onSubmit={handleInitiateAuction}>
              <div className="form-group">
                <label className="form-label">Cluster Target</label>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                  <button 
                    type="button"
                    onClick={() => setForm({...form, type: 'cpu'})}
                    style={{ 
                      padding: '0.5rem', 
                      borderRadius: '0.375rem', 
                      fontSize: '0.8125rem', 
                      border: '1px solid',
                      borderColor: form.type === 'cpu' ? 'var(--accent-blue)' : 'var(--border-color)',
                      backgroundColor: form.type === 'cpu' ? 'rgba(56, 189, 248, 0.1)' : 'transparent',
                      color: form.type === 'cpu' ? 'var(--accent-blue)' : 'var(--text-secondary)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.375rem'
                    }}
                  >
                    <Cpu size={14} /> CPU
                  </button>
                  <button 
                    type="button"
                    onClick={() => setForm({...form, type: 'gpu'})}
                    style={{ 
                      padding: '0.5rem', 
                      borderRadius: '0.375rem', 
                      fontSize: '0.8125rem', 
                      border: '1px solid',
                      borderColor: form.type === 'gpu' ? 'var(--accent-orange)' : 'var(--border-color)',
                      backgroundColor: form.type === 'gpu' ? 'rgba(251, 146, 60, 0.1)' : 'transparent',
                      color: form.type === 'gpu' ? 'var(--accent-orange)' : 'var(--text-secondary)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.375rem'
                    }}
                  >
                    <Zap size={14} /> GPU
                  </button>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Reference Hardware</label>
                <input 
                  type="text" 
                  className="form-input"
                  value={form.model}
                  onChange={(e) => setForm({...form, model: e.target.value})}
                  placeholder="e.g. Intel Xeon, NVIDIA A100"
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">Time Req (s)</label>
                  <input 
                    type="number" 
                    className="form-input"
                    value={form.time}
                    onChange={(e) => setForm({...form, time: e.target.value})}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Client IP</label>
                  <input 
                    type="text" 
                    className="form-input"
                    value={form.ip}
                    onChange={(e) => setForm({...form, ip: e.target.value})}
                  />
                </div>
              </div>

              <button 
                type="submit"
                className="btn-primary"
                style={{ width: '100%', marginTop: '0.5rem' }}
              >
                Initiate Auction
              </button>
            </form>
          </div>

          {/* Quick Info / Protocol Card */}
          <div className="card" style={{ backgroundColor: 'rgba(255, 255, 255, 0.02)' }}>
             <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
               <MessageSquare size={18} className="text-accent-blue" />
               <h4 style={{ margin: 0, fontSize: '0.9375rem' }}>Auction Protocol</h4>
             </div>
             <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
               {[
                 { title: 'Broadcast', text: 'Workload spec published to blockchain ledger.' },
                 { title: 'Calculate', text: 'Local nodes run Ollama models to find optimal bids.' },
                 { title: 'Vickrey', text: 'Second-price sealed-bid ensures honest pricing.' },
                 { title: 'Finalize', text: 'Winner executes; payment settled via smart contract.' }
               ].map((item, idx) => (
                 <div key={idx} style={{ display: 'flex', gap: '0.75rem' }}>
                   <div style={{ 
                     width: '20px', height: '20px', borderRadius: '50%', backgroundColor: 'var(--border-color)', 
                     display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.625rem', fontWeight: 700, flexShrink: 0
                   }}>
                     {idx + 1}
                   </div>
                   <div>
                     <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{item.title}</div>
                     <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{item.text}</div>
                   </div>
                 </div>
               ))}
             </div>
          </div>
        </div>
      </div>

      {/* Modern Terminal Logs */}
      <div className="card" style={{ 
        padding: 0, 
        backgroundColor: '#020617', 
        border: '1px solid #1e293b',
        boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5)'
      }}>
        <div style={{ 
          padding: '0.75rem 1.25rem', 
          backgroundColor: '#0f172a', 
          borderBottom: '1px solid #1e293b',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{ display: 'flex', gap: '0.375rem' }}>
              <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#ef4444' }}></div>
              <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#eab308' }}></div>
              <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#22c55e' }}></div>
            </div>
            <div style={{ width: '1px', height: '16px', backgroundColor: '#334155', margin: '0 0.5rem' }}></div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#94a3b8', fontSize: '0.8125rem', fontFamily: 'monospace' }}>
              <Terminal size={16} />
              <span>Distributed Orchestration Monitor</span>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.75rem', color: '#22c55e', fontWeight: 600 }}>
              <span style={{ width: '6px', height: '6px', borderRadius: '50%', backgroundColor: '#22c55e', boxShadow: '0 0 8px #22c55e' }}></span>
              LIVE FEED
            </div>
            <button 
              onClick={() => setLogs([])}
              style={{ color: '#64748b', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}
            >
              Clear Console
            </button>
          </div>
        </div>
        
        <div style={{ 
          height: '400px', 
          overflowY: 'auto', 
          padding: '1.25rem', 
          fontFamily: '"Fira Code", "Source Code Pro", monospace',
          fontSize: '0.8125rem',
          lineHeight: '1.6'
        }}>
          {logs.length === 0 && (
            <div style={{ color: '#334155', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '1rem' }}>
              <Activity size={32} />
              <span>Listening for orchestration events...</span>
            </div>
          )}
          {logs.map((log, idx) => {
            const isGlobal = log.sender.includes('Global');
            const isBlockchain = log.message.includes('🔗') || log.message.includes('Blockchain');
            const isWinner = log.message.includes('🏆');
            const isError = log.level === 'ERROR' || log.message.includes('❌') || log.message.includes('🚫');
            const isAction = log.message.includes('🎬') || log.message.includes('📡');
            
            let color = '#f8fafc'; // Default
            if (isGlobal) color = '#38bdf8';
            if (isBlockchain) color = '#c084fc';
            if (isWinner) color = '#4ade80';
            if (isError) color = '#f87171';
            if (isAction) color = '#fb923c';

            return (
              <div key={log.id || idx} style={{ 
                marginBottom: '0.25rem', 
                display: 'flex', 
                gap: '1rem',
                borderLeft: `2px solid ${isGlobal ? '#38bdf8' : '#334155'}`,
                paddingLeft: '0.75rem',
                opacity: idx === logs.length - 1 ? 1 : 0.85
              }}>
                <span style={{ color: '#475569', whiteSpace: 'nowrap' }}>
                  {new Date(log.timestamp).toLocaleTimeString([], { hour12: false })}
                </span>
                <span style={{ color: isGlobal ? '#38bdf8' : '#94a3b8', fontWeight: 700, minWidth: '100px' }}>
                  {log.sender.split('_')[0].toUpperCase()}
                </span>
                <span style={{ color: color, flex: 1, wordBreak: 'break-all' }}>
                  {log.message}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default AuctionView;
