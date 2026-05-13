import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { API_BASE_URL } from '../config';
import { Cpu, Database, Monitor, Zap, Activity } from 'lucide-react';

interface SystemInfo {
  cpu: {
    manufacturer: string;
    brand: string;
    cores: number;
    load: number;
    loadPerCore: number[];
    speed: number;
  };
  memory: {
    total: number;
    used: number;
    available: number;
  };
  gpu: {
    vendor: string;
    model: string;
    vram: number;
    utilizationGpu?: number;
    temperatureGpu?: number;
  }[];
  os: {
    distro: string;
    hostname: string;
  };
  timestamp: string;
}

const SystemMonitor: React.FC = () => {
  const [info, setInfo] = useState<SystemInfo | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchInfo = async () => {
      try {
        const res = await axios.get(`${API_BASE_URL}/api/system-info`);
        setInfo(res.data);
      } catch (e) {
        console.error('Failed to fetch system info', e);
      } finally {
        setLoading(false);
      }
    };
    fetchInfo();
    const interval = setInterval(fetchInfo, 2000);
    return () => clearInterval(interval);
  }, []);

  if (loading || !info) {
    return (
      <div className="btop-container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '400px' }}>
        <div className="animate-pulse" style={{ color: '#38bdf8' }}>SCANNING SYSTEM HARDWARE...</div>
      </div>
    );
  }

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getBarColor = (percent: number) => {
    if (percent > 80) return '#f87171'; // Red
    if (percent > 50) return '#fb923c'; // Orange
    return '#4ade80'; // Green
  };

  return (
    <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div className="btop-container">
        
        {/* CPU Section */}
        <div className="btop-section" style={{ gridColumn: '1 / -1' }}>
          <div className="btop-title">
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Cpu size={14} /> CPU: {info.cpu.brand}
            </span>
            <span>{info.cpu.load.toFixed(1)}%</span>
          </div>
          <div className="btop-bar-container">
            <div 
              className="btop-bar-fill" 
              style={{ width: `${info.cpu.load}%`, backgroundColor: getBarColor(info.cpu.load) }}
            />
          </div>
          <div className="btop-cpu-grid" style={{ marginTop: '1rem' }}>
            {info.cpu.loadPerCore.map((load, i) => (
              <div key={i} className="btop-cpu-item">
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                  <span>Core {i}</span>
                  <span>{load.toFixed(0)}%</span>
                </div>
                <div className="btop-bar-container" style={{ height: '4px' }}>
                  <div 
                    className="btop-bar-fill" 
                    style={{ width: `${load}%`, backgroundColor: '#38bdf8' }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Memory Section */}
        <div className="btop-section">
          <div className="btop-title">
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Database size={14} /> MEMORY
            </span>
            <span>{( (info.memory.used / info.memory.total) * 100 ).toFixed(1)}%</span>
          </div>
          <div className="btop-bar-container">
            <div 
              className="btop-bar-fill" 
              style={{ width: `${(info.memory.used / info.memory.total) * 100}%`, backgroundColor: '#c084fc' }}
            />
          </div>
          <div style={{ fontSize: '0.75rem', marginTop: '0.5rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#94a3b8' }}>Total:</span>
              <span>{formatBytes(info.memory.total)}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#94a3b8' }}>Used:</span>
              <span>{formatBytes(info.memory.used)}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#94a3b8' }}>Free:</span>
              <span>{formatBytes(info.memory.available)}</span>
            </div>
          </div>
        </div>

        {/* GPU Section */}
        <div className="btop-section">
          <div className="btop-title">
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Zap size={14} /> GPU STATUS
            </span>
          </div>
          {info.gpu.length > 0 ? info.gpu.map((g, i) => (
            <div key={i} style={{ marginBottom: i < info.gpu.length - 1 ? '1rem' : 0 }}>
              <div style={{ fontSize: '0.8rem', fontWeight: 600, marginBottom: '0.5rem' }}>{g.model}</div>
              <div className="btop-bar-container">
                <div 
                  className="btop-bar-fill" 
                  style={{ width: `${g.utilizationGpu || 0}%`, backgroundColor: '#fb923c' }}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: '#94a3b8' }}>
                <span>Util: {g.utilizationGpu || 0}%</span>
                <span>Temp: {g.temperatureGpu || 0}°C</span>
                <span>VRAM: {g.vram}MB</span>
              </div>
            </div>
          )) : (
            <div style={{ color: '#475569', fontSize: '0.75rem', textAlign: 'center', marginTop: '1rem' }}>
              NO GPU DETECTED
            </div>
          )}
        </div>

        {/* System Info & Processes (Mock or Simplified) */}
        <div className="btop-section" style={{ gridColumn: '1 / -1' }}>
           <div className="btop-title">
              <span style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Monitor size={14} /> SYSTEM: {info.os.hostname}
              </span>
              <span>{info.os.distro}</span>
           </div>
           <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem', fontSize: '0.75rem' }}>
              <div className="card" style={{ padding: '0.75rem', backgroundColor: '#0c0c0c' }}>
                <div style={{ color: '#38bdf8', fontWeight: 700, marginBottom: '0.25rem' }}>ORCHESTRATOR</div>
                <div style={{ color: '#4ade80' }}>RUNNING</div>
              </div>
              <div className="card" style={{ padding: '0.75rem', backgroundColor: '#0c0c0c' }}>
                <div style={{ color: '#38bdf8', fontWeight: 700, marginBottom: '0.25rem' }}>API GATEWAY</div>
                <div style={{ color: '#4ade80' }}>ACTIVE</div>
              </div>
              <div className="card" style={{ padding: '0.75rem', backgroundColor: '#0c0c0c' }}>
                <div style={{ color: '#38bdf8', fontWeight: 700, marginBottom: '0.25rem' }}>LOCAL NODE</div>
                <div style={{ color: '#4ade80' }}>LISTENING</div>
              </div>
           </div>
        </div>

      </div>
      
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#475569', fontSize: '0.75rem', fontFamily: 'monospace' }}>
        <span>UPTIME: 12d 4h 32m</span>
        <span>LAST UPDATE: {new Date(info.timestamp).toLocaleTimeString()}</span>
      </div>
    </div>
  );
};

export default SystemMonitor;
