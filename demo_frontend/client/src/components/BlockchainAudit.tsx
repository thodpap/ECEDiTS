import React, { useState, useEffect } from 'react';
import axios from 'axios';

const BlockchainAudit: React.FC = () => {
  const [balances, setBalances] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchBalances = async () => {
      try {
        const res = await axios.get('http://localhost:4000/api/balances');
        if (res.data.raw) {
          setBalances(res.data.raw.split('\n'));
        }
      } catch (e) {
        console.error('Failed to fetch blockchain data', e);
      } finally {
        setLoading(false);
      }
    };
    fetchBalances();
  }, []);

  return (
    <div className="card">
      <h3 style={{ marginBottom: '1.5rem' }}>Hyperledger Fabric Ledger Audit</h3>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.875rem' }}>
        Verifying cryptographic proof of settlement for participant nodes on the <code>businesschannel</code>.
      </p>
      
      {loading ? (
        <p>Polling ledger...</p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {balances.map((line, i) => (
            <div 
              key={i} 
              style={{ 
                padding: '0.75rem', 
                backgroundColor: 'var(--bg-primary)', 
                borderRadius: '0.375rem',
                fontFamily: 'monospace',
                fontSize: '0.875rem',
                borderLeft: line.includes('Success') ? '4px solid var(--accent-green)' : '4px solid var(--accent-blue)'
              }}
            >
              {line}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default BlockchainAudit;
