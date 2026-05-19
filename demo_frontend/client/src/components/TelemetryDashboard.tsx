'use client';

import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { Cpu, Zap, Activity, Monitor, MapPin, Database } from 'lucide-react';

const TelemetryDashboard: React.FC = () => {
  const [data, setData] = useState<{ cpu: any[], gpu: any[] }>({ cpu: [], gpu: [] });

  useEffect(() => {
    const fetchTelemetry = async () => {
      try {
        const res = await axios.get('http://localhost:4000/api/telemetry');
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
          <Monitor size={20} color="var(--accent-blue)" />
          <h3 style={{ margin: 0 }}>Active Worker Nodes (Global Telemetry)</h3>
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
                    <div style={{ fontWeight: 600 }}>{w.worker_hostname || 'Unknown'}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{w.cluster_ip} ({w.cluster_type?.toUpperCase()})</div>
                  </td>
                  <td style={{ maxWidth: '200px' }}>
                    <div style={{ fontSize: '0.875rem' }}>{w.cpu_model || w.gpu_model || 'Unknown Hardware'}</div>
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.875rem' }}>
                      <MapPin size={12} color="var(--accent-red)" />
                      {w.location || 'Unknown'}
                    </div>
                  </td>
                  <td>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                      <div style={{ color: 'var(--accent-green)', fontSize: '0.875rem' }}>⚡ {parseFloat(w.watts).toFixed(1)} Watts</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>🌡️ {parseFloat(w.temp).toFixed(1)}°C | 📊 {parseFloat(w.cpu_util).toFixed(1)}% Util</div>
                    </div>
                  </td>
                  <td>
                    <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                      <div>Cores: {w.total_cores || 'N/A'}</div>
                      <div>RAM: {w.total_memory_mb ? `${(w.total_memory_mb / 1024).toFixed(1)} GB` : 'N/A'}</div>
                    </div>
                  </td>
                  <td>
                    <div style={{ fontSize: '0.75rem' }}>{formatTime(w.timestamp)}</div>
                  </td>
                </tr>
              )) : (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-secondary)', padding: '2rem' }}>
                    Waiting for worker telemetry broadcast...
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
            <Cpu size={20} color="var(--accent-blue)" />
            <h3 style={{ margin: 0 }}>CPU Cluster Power (W)</h3>
          </div>
          <div style={{ height: 250, width: '100%' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.cpu}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis dataKey="timestamp" tickFormatter={formatTime} stroke="var(--text-secondary)" />
                <YAxis stroke="var(--text-secondary)" />
                <Tooltip 
                  labelFormatter={formatTime}
                  contentStyle={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border-color)' }}
                  itemStyle={{ color: 'var(--accent-blue)' }}
                />
                <Line type="monotone" dataKey="watts" stroke="var(--accent-blue)" strokeWidth={2} isAnimationActive={false} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.5rem' }}>
            <Zap size={20} color="var(--accent-orange)" />
            <h3 style={{ margin: 0 }}>GPU Cluster Power (W)</h3>
          </div>
          <div style={{ height: 250, width: '100%' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.gpu}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-color)" />
                <XAxis dataKey="timestamp" tickFormatter={formatTime} stroke="var(--text-secondary)" />
                <YAxis stroke="var(--text-secondary)" />
                <Tooltip 
                  labelFormatter={formatTime}
                  contentStyle={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border-color)' }}
                  itemStyle={{ color: 'var(--accent-orange)' }}
                />
                <Line type="monotone" dataKey="watts" stroke="var(--accent-orange)" strokeWidth={2} isAnimationActive={false} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TelemetryDashboard;
