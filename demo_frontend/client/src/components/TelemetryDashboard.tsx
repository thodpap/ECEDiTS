'use client';

import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { API_BASE_URL } from "@/config";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { Cpu, Zap, Activity, Monitor, MapPin, Database, Thermometer, BarChart3 } from 'lucide-react';

const TelemetryDashboard: React.FC = () => {
  const [data, setData] = useState<{ cpu: any[], gpu: any[] }>({ cpu: [], gpu: [] });

  useEffect(() => {
    const fetchTelemetry = async () => {
      try {
        const res = await axios.get(`${API_BASE_URL}/api/telemetry`);
        setData(res.data);
      } catch (e) {
        console.error('Failed to fetch telemetry', e);
      }
    };
    fetchTelemetry();
    const interval = setInterval(fetchTelemetry, 3000);
    return () => clearInterval(interval);
  }, []);

  const formatTime = (ts: any) => {
    if (!ts) return '';
    return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  };

  // Get unique workers and their latest status
  const getLatestWorkerStatus = () => {
    const workers: Record<string, any> = {};
    [...data.cpu, ...data.gpu].forEach(entry => {
      const id = entry.worker_hostname || entry.cluster_ip;
      if (!workers[id] || new Date(entry.timestamp) > new Date(workers[id].timestamp)) {
        workers[id] = entry;
      }
    });
    return Object.values(workers);
  };

  const latestWorkers = getLatestWorkerStatus();

  return (
    <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      
      {/* Live Worker Details Section */}
      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.5rem' }}>
          <div style={{ padding: '0.5rem', borderRadius: '0.625rem', backgroundColor: 'rgba(250, 204, 21, 0.1)', color: 'var(--accent-yellow)' }}>
            <Monitor size={20} />
          </div>
          <h3 style={{ margin: 0, fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.025em' }}>Active Worker Nodes</h3>
        </div>
        <div style={{ overflowX: 'auto' }}>
          <table className="table-modern">
            <thead>
              <tr>
                <th>Hostname / IP</th>
                <th>Hardware Model</th>
                <th>Location</th>
                <th>Metrics</th>
                <th>Resources</th>
                <th>Last Seen</th>
              </tr>
            </thead>
            <tbody>
              {latestWorkers.length > 0 ? latestWorkers.map((w, idx) => (
                <tr key={idx}>
                  <td>
                    <div style={{ fontWeight: 700, color: 'var(--accent-yellow)' }}>{w.worker_hostname || 'Unknown'}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{w.cluster_ip} ({w.cluster_type?.toUpperCase()})</div>
                  </td>
                  <td style={{ maxWidth: '200px' }}>
                    <div style={{ fontSize: '0.875rem', fontWeight: 500 }}>{w.cpu_model || w.gpu_model || 'Unknown Hardware'}</div>
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.875rem', fontWeight: 600 }}>
                      <MapPin size={14} color="var(--accent-red)" />
                      {w.location || 'Unknown'}
                    </div>
                  </td>
                  <td>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                      <div style={{ color: 'var(--accent-green)', fontSize: '0.9375rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <Zap size={14} /> {parseFloat(w.watts).toFixed(1)} Watts
                      </div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', fontWeight: 500, display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                          <Thermometer size={12} /> {parseFloat(w.temp).toFixed(1)}°C
                        </span>
                        <span style={{ color: 'rgba(255,255,255,0.1)' }}>|</span>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                          <BarChart3 size={12} /> {parseFloat(w.cpu_util).toFixed(1)}% Util
                        </span>
                      </div>
                    </div>
                  </td>
                  <td>
                    <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', fontWeight: 500 }}>
                      <div>Cores: <span style={{ color: 'var(--text-primary)' }}>{w.total_cores || 'N/A'}</span></div>
                      <div>RAM: <span style={{ color: 'var(--text-primary)' }}>{w.total_memory_mb ? `${(w.total_memory_mb / 1024).toFixed(1)} GB` : 'N/A'}</span></div>
                    </div>
                  </td>
                  <td>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{formatTime(w.timestamp)}</div>
                  </td>
                </tr>
              )) : (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-secondary)', padding: '3rem' }}>
                    <Activity size={32} style={{ opacity: 0.1, marginBottom: '1rem' }} />
                    <div>Waiting for worker telemetry broadcast...</div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Charts Section */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2rem' }}>
        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.5rem' }}>
            <div style={{ padding: '0.5rem', borderRadius: '0.625rem', backgroundColor: 'rgba(250, 204, 21, 0.1)', color: 'var(--accent-yellow)' }}>
              <Cpu size={20} />
            </div>
            <h3 style={{ margin: 0, fontWeight: 700 }}>CPU Cluster Power (W)</h3>
          </div>
          <div style={{ height: 280, width: '100%' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.cpu}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" vertical={false} />
                <XAxis dataKey="timestamp" tickFormatter={formatTime} stroke="var(--text-secondary)" fontSize={11} />
                <YAxis stroke="var(--text-secondary)" fontSize={11} />
                <Tooltip 
                  labelFormatter={formatTime}
                  contentStyle={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: '0.75rem', boxShadow: '0 10px 15px -3px rgba(0,0,0,0.3)' }}
                  itemStyle={{ color: 'var(--accent-yellow)', fontWeight: 700 }}
                />
                <Line type="monotone" dataKey="watts" stroke="var(--accent-yellow)" strokeWidth={3} isAnimationActive={false} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.5rem' }}>
            <div style={{ padding: '0.5rem', borderRadius: '0.625rem', backgroundColor: 'rgba(251, 146, 60, 0.1)', color: 'var(--accent-orange)' }}>
              <Zap size={20} />
            </div>
            <h3 style={{ margin: 0, fontWeight: 700 }}>GPU Cluster Power (W)</h3>
          </div>
          <div style={{ height: 280, width: '100%' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.gpu}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" vertical={false} />
                <XAxis dataKey="timestamp" tickFormatter={formatTime} stroke="var(--text-secondary)" fontSize={11} />
                <YAxis stroke="var(--text-secondary)" fontSize={11} />
                <Tooltip 
                  labelFormatter={formatTime}
                  contentStyle={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: '0.75rem', boxShadow: '0 10px 15px -3px rgba(0,0,0,0.3)' }}
                  itemStyle={{ color: 'var(--accent-orange)', fontWeight: 700 }}
                />
                <Line type="monotone" dataKey="watts" stroke="var(--accent-orange)" strokeWidth={3} isAnimationActive={false} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TelemetryDashboard;
