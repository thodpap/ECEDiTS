'use client';

import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { API_BASE_URL } from "@/config";
import { Database, Search, RefreshCw, BarChart3, ListChecks, Activity, ShieldCheck } from 'lucide-react';

const DataExplorer: React.FC = () => {
  const [activeSource, setActiveSource] = useState('global');
  const [activeTable, setActiveTable] = useState('auctions');
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  const sources = [
    { id: 'global', label: 'Global Marketplace', icon: <ShieldCheck size={16} /> },
    { id: 'cpu', label: 'CPU Cluster Internal', icon: <Activity size={16} /> },
    { id: 'gpu', label: 'GPU Cluster Internal', icon: <Activity size={16} /> },
  ];

  const tableManifest: Record<string, any[]> = {
    global: [
        { id: 'auctions', label: 'Marketplace Auctions', icon: <Database size={18} /> },
        { id: 'global_telemetry', label: 'Global Telemetry', icon: <Activity size={18} /> },
    ],
    cpu: [
        { id: 'task_logs', label: 'Local Tasks', icon: <ListChecks size={18} /> },
        { id: 'workload_averages', label: 'Power Averages', icon: <BarChart3 size={18} /> },
        { id: 'workload_metrics_history', label: 'Raw Metrics', icon: <Activity size={18} /> },
    ],
    gpu: [
        { id: 'task_logs', label: 'Local Tasks', icon: <ListChecks size={18} /> },
        { id: 'workload_averages', label: 'Power Averages', icon: <BarChart3 size={18} /> },
        { id: 'workload_metrics_history', label: 'Raw Metrics', icon: <Activity size={18} /> },
    ]
  };

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${API_BASE_URL}/api/explorer/${activeSource}/${activeTable}`);
      setData(res.data);
    } catch (e) {
      console.error('Failed to fetch explorer content', e);
      setData([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Reset table if it doesn't exist in the new source
    const availableTables = tableManifest[activeSource];
    if (!availableTables.find(t => t.id === activeTable)) {
      setActiveTable(availableTables[0].id);
    } else {
      fetchData();
    }
  }, [activeSource]);

  useEffect(() => {
    fetchData();
  }, [activeTable]);

  const filteredData = data.filter(item => {
    const searchLower = search.toLowerCase();
    return Object.values(item).some(val => 
      String(val).toLowerCase().includes(searchLower)
    );
  });

  const renderTable = () => {
    if (filteredData.length === 0) {
      return (
        <div style={{ padding: '4rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Search size={48} style={{ marginBottom: '1rem', opacity: 0.2 }} />
          <p>No matching records found in {activeTable.replace('_', ' ')}.</p>
        </div>
      );
    }

    const columns = Object.keys(filteredData[0]);

    return (
      <div style={{ overflowX: 'auto' }}>
        <table className="table-modern">
          <thead>
            <tr>
              {columns.map(col => (
                <th key={col}>{col.replace('_', ' ').toUpperCase()}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filteredData.map((row, idx) => (
              <tr key={idx}>
                {columns.map(col => {
                    const val = row[col];
                    const isPrice = col.includes('price') || col.includes('watts');
                    const isId = col.includes('id');
                    
                    return (
                      <td key={col} style={{ 
                        fontFamily: isId || isPrice ? 'monospace' : 'inherit',
                        color: isPrice ? 'var(--accent-green)' : 'inherit'
                      }}>
                        {typeof val === 'number' && !isId ? val.toFixed(2) : String(val)}
                      </td>
                    );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      
      {/* Source & Table Selection */}
      <div style={{ display: 'grid', gridTemplateColumns: '280px 1fr', gap: '1.5rem', alignItems: 'start' }}>
        
        {/* Source Selector */}
        <div className="card" style={{ padding: '1rem' }}>
          <span style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--text-secondary)', marginLeft: '0.5rem', marginBottom: '0.75rem', display: 'block', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Database Source</span>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
            {sources.map(s => (
                <button 
                  key={s.id}
                  onClick={() => setActiveSource(s.id)}
                  style={{ 
                    padding: '0.875rem', 
                    borderRadius: '0.5rem', 
                    textAlign: 'left', 
                    display: 'flex', 
                    alignItems: 'center', 
                    gap: '1rem',
                    fontSize: '0.9375rem',
                    fontWeight: activeSource === s.id ? 700 : 500,
                    backgroundColor: activeSource === s.id ? 'rgba(250, 204, 21, 0.1)' : 'transparent',
                    color: activeSource === s.id ? 'var(--accent-yellow)' : 'var(--text-secondary)',
                    border: activeSource === s.id ? '1px solid rgba(250, 204, 21, 0.2)' : '1px solid transparent',
                    cursor: 'pointer',
                    transition: 'all 0.2s ease'
                  }}
                >
                    <span style={{ opacity: activeSource === s.id ? 1 : 0.7 }}>{s.icon}</span>
                    {s.label}
                </button>
            ))}
          </div>
        </div>

        {/* Table Selector */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem' }}>
          {tableManifest[activeSource].map(t => (
            <button 
              key={t.id}
              onClick={() => setActiveTable(t.id)}
              className="card"
              style={{ 
                padding: '0.875rem 1.5rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '0.75rem',
                border: activeTable === t.id ? '2px solid var(--accent-yellow)' : '2px solid var(--border-color)',
                backgroundColor: activeTable === t.id ? 'rgba(250, 204, 21, 0.05)' : 'var(--bg-secondary)',
                fontSize: '0.9375rem',
                fontWeight: 700,
                color: activeTable === t.id ? 'var(--accent-yellow)' : 'var(--text-primary)',
                transition: 'all 0.2s ease'
              }}
            >
                {t.icon} {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Data Explorer Card */}
      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ padding: '1.5rem 2rem', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <div style={{ padding: '0.625rem', borderRadius: '0.75rem', backgroundColor: 'rgba(250, 204, 21, 0.15)', color: 'var(--accent-yellow)', boxShadow: '0 0 15px rgba(250, 204, 21, 0.1)' }}>
              <Database size={22} />
            </div>
            <div>
                <h3 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--text-primary)' }}>{tableManifest[activeSource].find(t => t.id === activeTable)?.label}</h3>
                <span style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', fontWeight: 500 }}>Source: {sources.find(s => s.id === activeSource)?.label}</span>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <div style={{ position: 'relative' }}>
                <Search size={16} style={{ position: 'absolute', left: '0.75rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-secondary)' }} />
                <input 
                    type="text" 
                    placeholder="Search records..." 
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    className="form-input"
                    style={{ paddingLeft: '2.5rem', width: '250px' }}
                />
            </div>
            <button onClick={fetchData} className="btn-small" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                Refresh
            </button>
          </div>
        </div>

        {loading ? (
            <div style={{ padding: '5rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
                <div className="animate-spin" style={{ display: 'inline-block', marginBottom: '1rem' }}>
                    <RefreshCw size={32} />
                </div>
                <p>Querying {activeSource.toUpperCase()} source...</p>
            </div>
        ) : renderTable()}
      </div>
    </div>
  );
};

export default DataExplorer;
