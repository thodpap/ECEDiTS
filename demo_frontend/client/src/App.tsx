import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Network, Zap, History, Shield, Activity, Database } from 'lucide-react';
import { SystemStatus } from './types';
import NetworkMap from './components/NetworkMap';
import AuctionView from './components/AuctionView';
import TelemetryDashboard from './components/TelemetryDashboard';
import BlockchainAudit from './components/BlockchainAudit';
import DataExplorer from './components/DataExplorer';

const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState(() => localStorage.getItem('activeTab') || 'topology');
  const [status, setStatus] = useState<SystemStatus | null>(null);

  useEffect(() => {
    localStorage.setItem('activeTab', activeTab);
  }, [activeTab]);

  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const res = await axios.get('http://localhost:4000/api/system-status');
        setStatus(res.data);
      } catch (e) {
        console.error('Status check failed', e);
      }
    };
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <h1 style={{ fontSize: '1.5rem', marginBottom: '2rem', color: 'var(--accent-blue)' }}>ECEDiTS</h1>
        
        <nav style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {[
            { id: 'topology', label: 'Network Map', icon: <Network size={20} /> },
            { id: 'auctions', label: 'Auction House', icon: <Zap size={20} /> },
            { id: 'data', label: 'Global Ledger', icon: <Database size={20} /> },
            { id: 'telemetry', label: 'Live Telemetry', icon: <Activity size={20} /> },
            { id: 'blockchain', label: 'Blockchain Audit', icon: <Shield size={20} /> },
          ].map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.75rem',
                padding: '0.75rem',
                borderRadius: '0.5rem',
                color: activeTab === item.id ? 'var(--text-primary)' : 'var(--text-secondary)',
                backgroundColor: activeTab === item.id ? 'var(--bg-primary)' : 'transparent',
                textAlign: 'left',
                width: '100%'
              }}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </nav>

        <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid var(--border-color)' }}>
          {[
            { label: 'Marketplace', key: 'globalOrchestrator' },
            { label: 'Blockchain', key: 'blockchain' },
            { label: 'CPU Cluster', key: 'cpuCluster' },
            { label: 'GPU Cluster', key: 'gpuCluster' }
          ].map(item => (
            <div key={item.key} style={{ display: 'flex', alignItems: 'center', marginBottom: '0.4rem' }}>
              <span className={`status-dot status-${status?.[item.key as keyof SystemStatus]?.toString().toLowerCase() || 'unknown'}`} />
              <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{item.label}: {status?.[item.key as keyof SystemStatus]?.toString() || '...'}</span>
            </div>
          ))}
        </div>
      </aside>

      <main className="main-content">
        <header className="header">
          <h2 style={{ textTransform: 'capitalize' }}>{activeTab.replace('-', ' ')}</h2>
          <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
            System Time: {status ? new Date(status.timestamp).toLocaleTimeString() : '--:--:--'}
          </div>
        </header>

        <div className="content">
          {activeTab === 'topology' && <NetworkMap />}
          {activeTab === 'auctions' && <AuctionView />}
          {activeTab === 'data' && <DataExplorer />}
          {activeTab === 'telemetry' && <TelemetryDashboard />}
          {activeTab === 'blockchain' && <BlockchainAudit />}
        </div>
      </main>
    </div>
  );
};

export default App;
