'use client';

import React, { useState, useEffect } from 'react';
import axios from 'axios';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Network, Zap, Activity, Database } from 'lucide-react';
import { SystemStatus } from '../types';
import './globals.css';

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const [status, setStatus] = useState<SystemStatus | null>(null);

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

  const navItems = [
    { id: 'topology', label: 'Cluster Topology', path: '/topology', icon: <Network size={20} /> },
    { id: 'auctions', label: 'Auction Administration', path: '/auctions', icon: <Zap size={20} /> },
    { id: 'data', label: 'Database', path: '/database', icon: <Database size={20} /> },
    { id: 'telemetry', label: 'Live Telemetry', path: '/telemetry', icon: <Activity size={20} /> },
  ];

  return (
    <html lang="en">
      <body>
        <div className="dashboard">
          <aside className="sidebar">
            <h1 style={{ fontSize: '1.5rem', marginBottom: '2rem', color: 'var(--accent-blue)' }}>ECEDiTS</h1>
            
            <nav style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {navItems.map((item) => (
                <Link
                  key={item.id}
                  href={item.path}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.75rem',
                    padding: '0.75rem',
                    borderRadius: '0.5rem',
                    color: pathname === item.path ? 'var(--text-primary)' : 'var(--text-secondary)',
                    backgroundColor: pathname === item.path ? 'var(--bg-primary)' : 'transparent',
                    textAlign: 'left',
                    width: '100%',
                    textDecoration: 'none'
                  }}
                >
                  {item.icon}
                  {item.label}
                </Link>
              ))}
            </nav>

            <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid var(--border-color)' }}>
              {[
                { label: 'Marketplace', key: 'globalOrchestrator' },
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
              <h2 style={{ textTransform: 'capitalize' }}>
                {pathname === '/' ? 'topology' : pathname.replace('/', '').replace('-', ' ')}
              </h2>
              <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                System Time: {status ? new Date(status.timestamp).toLocaleTimeString() : '--:--:--'}
              </div>
            </header>

            <div className="content">
              {children}
            </div>
          </main>
        </div>
      </body>
    </html>
  );
}
