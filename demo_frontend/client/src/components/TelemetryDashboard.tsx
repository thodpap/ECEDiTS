import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      <div className="card">
        <h3 style={{ marginBottom: '1.5rem' }}>CPU Cluster Power (Watts)</h3>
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
        <h3 style={{ marginBottom: '1.5rem' }}>GPU Cluster Power (Watts)</h3>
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
  );
};

export default TelemetryDashboard;
