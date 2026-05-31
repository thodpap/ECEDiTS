'use client';

import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { API_BASE_URL } from "@/config";
import { Auction, OrchestratorLog } from '../types';
import { Terminal, MessageSquare, History, PlayCircle, Cpu, Zap, Activity, ShieldCheck, ChevronRight, X } from 'lucide-react';

const AuctionView: React.FC = () => {
  const [auctions, setAuctions] = useState<Auction[]>([]);
  const [logs, setLogs] = useState<OrchestratorLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedAuction, setSelectedAuction] = useState<string | null>(null);
  const [bids, setBids] = useState<any[]>([]);
  const [benchmarks, setBenchmarks] = useState<{cpu: string[], gpu: string[]}>({cpu: [], gpu: []});
  const logEndRef = useRef<HTMLDivElement>(null);

  const [form, setForm] = useState({
    type: 'cpu',
    model: 'Intel Xeon Gold',
    time: '300',
    memory: '1024',
    ip: '10.0.0.5',
    workload: ''
  });

  const handleInitiateAuction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.workload) {
      alert("Please select a benchmark workload.");
      return;
    }

    const workloadId = `demo-${Math.floor(Math.random() * 10000)}`;

    try {
      await axios.get(`${API_BASE_URL}/api/start-auction`, {
        params: {
          workload_id: workloadId,
          cpu_name: form.model,
          time: form.time,
          memory: form.memory,
          ip: form.ip,
          workload_type: form.type,
          workload_name: form.workload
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
        axios.get(`${API_BASE_URL}/api/auctions`),
        axios.get(`${API_BASE_URL}/api/logs`)
      ]);
      setAuctions(auctionRes.data);
      setLogs(logRes.data.reverse()); // Show newest at bottom for terminal feel
    } catch (e) {
      console.error('Failed to fetch data', e);
    } finally {
      setLoading(false);
    }
  };

  const fetchBenchmarks = async () => {
    try {
      const res = await axios.get(`${API_BASE_URL}/api/benchmarks`);
      setBenchmarks(res.data);
    } catch (e) {
      console.error('Failed to fetch benchmarks', e);
    }
  };

  const fetchBids = async (id: string) => {
    try {
      const res = await axios.get(`${API_BASE_URL}/api/bids/${id}`);
      setBids(res.data);
      setSelectedAuction(id);
    } catch (e) {
      console.error('Failed to fetch bids', e);
    }
  };

  useEffect(() => {
    fetchData();
    fetchBenchmarks();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    // logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  return (
    <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: '2rem' }}>
        
        {/* Left Column: Marketplace */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
          
          {/* Main Auction Table Card */}
          <div className="card" style={{ padding: 0, overflow: 'hidden', boxShadow: '0 10px 30px -10px rgba(0,0,0,0.5)' }}>
            <div style={{ 
              padding: '1.5rem', 
              background: 'linear-gradient(90deg, rgba(250, 204, 21, 0.05) 0%, transparent 100%)',
              borderBottom: '1px solid var(--border-color)', 
              display: 'flex', 
              justifyContent: 'space-between', 
              alignItems: 'center' 
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <div style={{ 
                  padding: '0.5rem', 
                  borderRadius: '0.625rem', 
                  backgroundColor: 'rgba(250, 204, 21, 0.15)', 
                  color: 'var(--accent-yellow)',
                  boxShadow: '0 0 15px rgba(250, 204, 21, 0.2)'
                }}>
                  <History size={20} />
                </div>
                <div>
                  <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.1rem', color: 'var(--text-primary)' }}>Active Marketplace</h3>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                    <span style={{ width: '6px', height: '6px', borderRadius: '50%', backgroundColor: 'var(--accent-yellow)', boxShadow: '0 0 5px var(--accent-yellow)' }}></span>
                    Real-time Auction Ledger
                  </div>
                </div>
              </div>
              <Activity size={18} className="text-accent-yellow" />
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
                      backgroundColor: selectedAuction === a.workload_id ? 'rgba(250, 204, 21, 0.03)' : 'transparent',
                      transition: 'background-color 0.2s'
                    }}>
                      <td style={{ fontWeight: 700, color: 'var(--accent-yellow)' }}>{a.workload_id}</td>
                      <td>
                         <span className="badge" style={{ 
                           backgroundColor: a.resource_type === 'gpu' ? 'rgba(251, 146, 60, 0.1)' : 'rgba(250, 204, 21, 0.1)', 
                           color: a.resource_type === 'gpu' ? 'var(--accent-orange)' : 'var(--accent-yellow)',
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
                      <td style={{ fontFamily: 'monospace', fontWeight: 700 }}>
                        {a.final_price ? (
                          <span style={{ color: 'var(--accent-green)', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                             <span style={{ fontSize: '1.1rem' }}>€</span>
                             {Number(a.final_price).toFixed(2)}
                          </span>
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
            <div className="card animate-fade-in" style={{ borderColor: 'var(--accent-yellow)', boxShadow: '0 0 20px rgba(250, 204, 21, 0.1)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
                <h4 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 700 }}>
                  <Zap size={18} className="text-accent-yellow" />
                  Bids for <span className="text-accent-yellow">{selectedAuction}</span>
                </h4>
                <button onClick={() => setSelectedAuction(null)} className="btn-small" style={{ padding: '0.25rem' }}>
                  <X size={16} />
                </button>
              </div>
              
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1rem' }}>
                {bids.length === 0 ? (
                  <p style={{ gridColumn: '1/-1', textAlign: 'center', padding: '2rem', color: 'var(--text-secondary)' }}>
                    Waiting for clusters to submit bids...
                  </p>
                ) : (
                  bids.map((b, i) => {
                    const auction = auctions.find(a => a.workload_id === selectedAuction);
                    const isWinner = auction?.winner === b.bidder_ip;
                    
                    return (
                      <div key={i} className="card" style={{ 
                        padding: '1.25rem', 
                        backgroundColor: isWinner ? 'rgba(74, 222, 128, 0.05)' : 'var(--bg-primary)', 
                        borderColor: isWinner ? 'var(--accent-green)' : 'var(--border-color)',
                        transition: 'all 0.2s', 
                        cursor: 'default',
                        boxShadow: isWinner ? '0 0 15px -5px var(--accent-green)' : 'var(--card-shadow)',
                        position: 'relative',
                        overflow: 'hidden'
                      }} onMouseOver={(e) => e.currentTarget.style.transform = 'translateY(-2px)'} onMouseOut={(e) => e.currentTarget.style.transform = 'translateY(0)'}>
                        {isWinner && (
                          <div style={{ 
                            position: 'absolute', top: 0, right: 0, 
                            backgroundColor: 'var(--accent-green)', color: 'var(--bg-primary)',
                            padding: '0.1rem 0.6rem', fontSize: '0.625rem', fontWeight: 800,
                            borderRadius: '0 0 0 0.5rem', textTransform: 'uppercase'
                          }}>
                            Winning Bid
                          </div>
                        )}
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1rem' }}>
                          <div style={{ display: 'flex', flexDirection: 'column' }}>
                            <div style={{ fontWeight: 700, fontSize: '0.9375rem', color: isWinner ? 'var(--accent-green)' : 'var(--text-primary)' }}>{b.bidder_ip}</div>
                            <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Provider Node</div>
                          </div>
                          <div style={{ color: 'var(--accent-green)', fontWeight: 800, fontSize: '1.125rem', display: 'flex', alignItems: 'center', gap: '0.2rem' }}>
                            <span style={{ fontSize: '0.9rem' }}>€</span>{Number(b.price).toFixed(2)}
                          </div>
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid rgba(255,255,255,0.05)', paddingBottom: '0.25rem' }}>
                            <span>Hardware:</span>
                            <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{b.cpu_model.split('::')[1]}</span>
                          </div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid rgba(255,255,255,0.05)', paddingBottom: '0.25rem' }}>
                            <span>Est. Power:</span>
                            <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{b.expected_watts} W</span>
                          </div>
                          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                            <span>Est. Time:</span>
                            <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{b.expected_time}s</span>
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right Column: Controls */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          
          {/* Auction Control Panel */}
          <div className="card" style={{ 
            border: '2px solid var(--accent-yellow)', 
            backgroundColor: 'rgba(250, 204, 21, 0.03)',
            boxShadow: '0 0 25px -5px rgba(250, 204, 21, 0.1)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', marginBottom: '1.25rem' }}>
               <div style={{ color: 'var(--accent-yellow)', display: 'flex', position: 'relative' }}>
                 <PlayCircle size={22} />
                 <span style={{ position: 'absolute', top: -2, right: -2, width: 8, height: 8, backgroundColor: 'var(--accent-yellow)', borderRadius: '50%', border: '2px solid var(--bg-secondary)', boxShadow: '0 0 5px var(--accent-yellow)' }}></span>
               </div>
               <h3 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.025em' }}>Launch Workload</h3>
            </div>
            
            <form onSubmit={handleInitiateAuction}>
              <div className="form-group">
                <label className="form-label">Cluster Target</label>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                  <button 
                    type="button"
                    onClick={() => setForm({...form, type: 'cpu', workload: ''})}
                    style={{ 
                      padding: '0.625rem', 
                      borderRadius: '0.5rem', 
                      fontSize: '0.8125rem', 
                      fontWeight: 700,
                      border: '2px solid',
                      borderColor: form.type === 'cpu' ? 'var(--accent-yellow)' : 'var(--border-color)',
                      backgroundColor: form.type === 'cpu' ? 'rgba(250, 204, 21, 0.15)' : 'transparent',
                      color: form.type === 'cpu' ? 'var(--accent-yellow)' : 'var(--text-secondary)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem',
                      transition: 'all 0.2s ease'
                    }}
                  >
                    <Cpu size={14} /> CPU
                  </button>
                  <button 
                    type="button"
                    onClick={() => setForm({...form, type: 'gpu', workload: ''})}
                    style={{ 
                      padding: '0.625rem', 
                      borderRadius: '0.5rem', 
                      fontSize: '0.8125rem', 
                      fontWeight: 700,
                      border: '2px solid',
                      borderColor: form.type === 'gpu' ? 'var(--accent-orange)' : 'var(--border-color)',
                      backgroundColor: form.type === 'gpu' ? 'rgba(251, 146, 60, 0.15)' : 'transparent',
                      color: form.type === 'gpu' ? 'var(--accent-orange)' : 'var(--text-secondary)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem',
                      transition: 'all 0.2s ease'
                    }}
                  >
                    <Zap size={14} /> GPU
                  </button>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Benchmark Workload</label>
                <select 
                  className="form-input"
                  value={form.workload}
                  onChange={(e) => setForm({...form, workload: e.target.value})}
                  required
                  style={{ appearance: 'none', cursor: 'pointer' }}
                >
                  <option value="" disabled>Select a benchmark...</option>
                  {(form.type === 'cpu' ? benchmarks.cpu : benchmarks.gpu).map(b => (
                    <option key={b} value={b}>{b}</option>
                  ))}
                </select>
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
                  <label className="form-label">Memory Req (MB)</label>
                  <input 
                    type="number" 
                    className="form-input"
                    value={form.memory}
                    onChange={(e) => setForm({...form, memory: e.target.value})}
                  />
                </div>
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
               <MessageSquare size={18} className="text-accent-yellow" />
               <h4 style={{ margin: 0, fontSize: '0.9375rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Auction Protocol</h4>
             </div>
             <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
               {[
                 { title: 'Broadcast', text: 'Workload requirements published to clusters.' },
                 { title: 'Calculate', text: 'Local nodes run AI models to find optimal configurations.' },
                 { title: 'Auction', text: 'Competitive bidding process selects most efficient provider.' },
                 { title: 'Finalize', text: 'Winner executes; performance metrics verified.' }
               ].map((item, idx) => (
                 <div key={idx} style={{ display: 'flex', gap: '1rem' }}>
                   <div style={{ 
                     width: '24px', height: '24px', borderRadius: '50%', backgroundColor: 'rgba(250, 204, 21, 0.1)', 
                     color: 'var(--accent-yellow)',
                     display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.75rem', fontWeight: 800, flexShrink: 0,
                     border: '1px solid rgba(250, 204, 21, 0.3)'
                   }}>
                     {idx + 1}
                   </div>
                   <div>
                     <div style={{ fontSize: '0.8125rem', fontWeight: 700, color: 'var(--text-primary)' }}>{item.title}</div>
                     <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', lineHeight: '1.4' }}>{item.text}</div>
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
        backgroundColor: '#010409', 
        border: '2px solid var(--border-color)',
        boxShadow: '0 20px 50px -12px rgba(0, 0, 0, 0.5)',
        position: 'relative',
        overflow: 'hidden'
      }}>
        <div style={{ 
          position: 'absolute', top: 0, left: '50%', transform: 'translateX(-50%)',
          width: '60%', height: '2px', background: 'linear-gradient(90deg, transparent, var(--accent-yellow), transparent)',
          opacity: 0.6
        }}></div>
        <div style={{ 
          padding: '1rem 1.5rem', 
          backgroundColor: '#0d1117', 
          borderBottom: '1px solid var(--border-color)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#ff5f56' }}></div>
              <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#ffbd2e' }}></div>
              <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#27c93f' }}></div>
            </div>
            <div style={{ width: '1px', height: '20px', backgroundColor: '#30363d', margin: '0 0.5rem' }}></div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', color: 'var(--accent-yellow)', fontSize: '0.8125rem', fontFamily: 'monospace', fontWeight: 700, letterSpacing: '0.05em' }}>
              <Terminal size={16} />
              <span>ORCHESTRATION_ENGINE_v3.1.0</span>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.75rem', color: 'var(--accent-green)', fontWeight: 800, letterSpacing: '0.05em' }}>
              <span className="status-dot status-up" style={{ width: '6px', height: '6px' }}></span>
              LIVE_STREAM
            </div>
            <button 
              onClick={() => setLogs([])}
              style={{ color: '#8b949e', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem', textTransform: 'uppercase', fontWeight: 700, transition: 'color 0.2s' }}
              onMouseOver={(e) => e.currentTarget.style.color = 'var(--accent-red)'}
              onMouseOut={(e) => e.currentTarget.style.color = '#8b949e'}
            >
              Flush
            </button>
          </div>
        </div>
        
        <div style={{ 
          height: '450px', 
          overflowY: 'auto', 
          padding: '1.5rem', 
          fontFamily: '"Fira Code", "Source Code Pro", monospace',
          fontSize: '0.875rem',
          lineHeight: '1.7',
          backgroundColor: '#010409'
        }}>
          {logs.length === 0 && (
            <div style={{ color: '#484f58', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '1.5rem' }}>
              <Activity size={48} style={{ opacity: 0.2 }} />
              <span style={{ fontWeight: 600, fontSize: '1rem', letterSpacing: '0.05em' }}>WAITING_FOR_ORCHESTRATION_EVENTS...</span>
            </div>
          )}
          {logs.map((log, idx) => {
            const isGlobal = log.sender.includes('Global');
            
            // Extract icon and clean message
            let displayMessage = log.message;
            let IconComponent = null;
            let iconColor = 'var(--text-secondary)';

            if (log.message.includes('🏆')) {
              IconComponent = ShieldCheck;
              iconColor = 'var(--accent-green)';
              displayMessage = displayMessage.replace('🏆', '').trim();
            } else if (log.message.includes('❌') || log.message.includes('🚫') || log.level === 'ERROR') {
              IconComponent = X;
              iconColor = 'var(--accent-red)';
              displayMessage = displayMessage.replace(/[❌🚫]/g, '').trim();
            } else if (log.message.includes('🎬')) {
              IconComponent = PlayCircle;
              iconColor = 'var(--accent-blue)';
              displayMessage = displayMessage.replace('🎬', '').trim();
            } else if (log.message.includes('📡')) {
              IconComponent = Activity;
              iconColor = 'var(--accent-yellow)';
              displayMessage = displayMessage.replace('📡', '').trim();
            }

            let textColor = '#e6edf3';
            if (isGlobal) textColor = 'var(--accent-yellow)';
            if (log.message.includes('🏆')) textColor = 'var(--accent-green)';
            if (log.level === 'ERROR' || log.message.includes('❌')) textColor = 'var(--accent-red)';

            return (
              <div key={log.id || idx} style={{ 
                marginBottom: '0.6rem', 
                display: 'flex', 
                gap: '1.25rem',
                borderLeft: `3px solid ${isGlobal ? 'var(--accent-yellow)' : '#30363d'}`,
                paddingLeft: '1rem',
                opacity: idx === logs.length - 1 ? 1 : 0.9,
                animation: 'fadeIn 0.3s ease-out',
                alignItems: 'flex-start'
              }}>
                <span style={{ color: '#8b949e', whiteSpace: 'nowrap', fontSize: '0.75rem', fontWeight: 500, paddingTop: '0.2rem' }}>
                  [{new Date(log.timestamp).toLocaleTimeString([], { hour12: false })}]
                </span>
                <span style={{ color: isGlobal ? 'var(--accent-yellow)' : '#c9d1d9', fontWeight: 800, minWidth: '110px', fontSize: '0.8125rem', paddingTop: '0.2rem' }}>
                  {log.sender.split('_')[0].toUpperCase()}
                </span>
                
                <div style={{ display: 'flex', gap: '0.75rem', flex: 1, alignItems: 'flex-start' }}>
                  {IconComponent && (
                    <div style={{ color: iconColor, paddingTop: '0.2rem' }}>
                      <IconComponent size={16} />
                    </div>
                  )}
                  <span style={{ color: textColor, flex: 1, wordBreak: 'break-all', fontWeight: log.message.includes('🏆') ? 700 : 400 }}>
                    {displayMessage}
                  </span>
                </div>
              </div>
            );
          })}
          <div ref={logEndRef} />
        </div>
      </div>
    </div>
  );
};

export default AuctionView;
