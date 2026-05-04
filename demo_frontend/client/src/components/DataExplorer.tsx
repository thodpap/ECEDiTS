import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Database, Search, RefreshCw, BarChart3, ListChecks, FileText, Activity, ShieldCheck } from 'lucide-react';

const DataExplorer: React.FC = () => {
  const [activeSource, setActiveSource] = useState('global');
  const [activeTable, setActiveTable] = useState('evaluations');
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
        { id: 'evaluations', label: 'Cluster Evaluations', icon: <BarChart3 size={18} /> },
        { id: 'auctions', label: 'Marketplace Auctions', icon: <Database size={18} /> },
        { id: 'bids', label: 'Sealed Bids', icon: <ListChecks size={18} /> },
        { id: 'orchestrator_logs', label: 'System Audit Logs', icon: <FileText size={18} /> },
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
      const res = await axios.get(`http://localhost:4000/api/explorer/${activeSource}/${activeTable}`);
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
        <div className="card" style={{ padding: '0.75rem' }}>
          <span style={{ fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-secondary)', marginLeft: '0.5rem', marginBottom: '0.5rem', display: 'block', textTransform: 'uppercase' }}>Database Source</span>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
            {sources.map(s => (
                <button 
                  key={s.id}
                  onClick={() => setActiveSource(s.id)}
                  style={{ 
                    padding: '0.75rem', 
                    borderRadius: '0.375rem', 
                    textAlign: 'left', 
                    display: 'flex', 
                    alignItems: 'center', 
                    gap: '0.75rem',
                    fontSize: '0.875rem',
                    backgroundColor: activeSource === s.id ? 'rgba(56, 189, 248, 0.1)' : 'transparent',
                    color: activeSource === s.id ? 'var(--accent-blue)' : 'var(--text-secondary)',
                    border: 'none',
                    cursor: 'pointer'
                  }}
                >
                    {s.icon} {s.label}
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
                padding: '0.75rem 1.25rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '0.75rem',
                border: activeTable === t.id ? '1px solid var(--accent-blue)' : '1px solid var(--border-color)',
                backgroundColor: activeTable === t.id ? 'rgba(56, 189, 248, 0.05)' : 'var(--bg-secondary)',
                fontSize: '0.875rem',
                fontWeight: 600,
                color: activeTable === t.id ? 'var(--accent-blue)' : 'var(--text-primary)'
              }}
            >
                {t.icon} {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Data Explorer Card */}
      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ padding: '1.5rem', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{ padding: '0.5rem', borderRadius: '0.5rem', backgroundColor: 'rgba(56, 189, 248, 0.1)', color: 'var(--accent-blue)' }}>
              <Database size={20} />
            </div>
            <div>
                <h3 style={{ fontSize: '1.125rem', fontWeight: 600 }}>{tableManifest[activeSource].find(t => t.id === activeTable)?.label}</h3>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Source: {sources.find(s => s.id === activeSource)?.label}</span>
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
                <p>Querying {activeSource.toUpperCase()} database...</p>
            </div>
        ) : renderTable()}
      </div>
    </div>
  );
};

export default DataExplorer;
