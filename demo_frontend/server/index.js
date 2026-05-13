const express = require('express');
const axios = require('axios');
const cors = require('cors');
const morgan = require('morgan');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 4000;

const GLOBAL_ORCHESTRATOR_URL = process.env.GLOBAL_ORCHESTRATOR_URL || 'http://localhost:3000';

const dbDirs = {
  global: path.join(__dirname, '../../transactions/fabric-py/fabric-sdk-py/global_orchestrator_setup/global_db_data'),
  cpu: path.join(__dirname, '../../transactions/fabric-py/fabric-sdk-py/cpu_cluster_setup/cpu_db_data'),
  gpu: path.join(__dirname, '../../transactions/fabric-py/fabric-sdk-py/gpu_cluster_setup/gpu_db_data')
};

app.use(cors());
app.use(morgan('dev'));
app.use(express.json());

// Helper to query CSVs safely, acting as a mock DB
async function queryDB(config, table) {
  const dir = dbDirs[config];
  if (!dir) return [];
  const file = path.join(dir, `${table}.csv`);
  if (!fs.existsSync(file)) return [];
  
  try {
    const content = fs.readFileSync(file, 'utf8');
    const lines = content.split('\n').filter(l => l.trim() !== '');
    if (lines.length === 0) return [];
    
    const headers = lines[0].split(/,(?=(?:(?:[^"]*"){2})*[^"]*$)/).map(h => h.replace(/^"|"$/g, '').trim());
    
    let rows = [];
    for (let i = 1; i < lines.length; i++) {
        const values = lines[i].split(/,(?=(?:(?:[^"]*"){2})*[^"]*$)/).map(v => v ? v.replace(/^"|"$/g, '').trim() : '');
        let row = {};
        for(let j=0; j<headers.length; j++) {
            row[headers[j]] = values[j] || '';
        }
        rows.push(row);
    }
    return rows.reverse().slice(0, 100);
  } catch (err) {
    console.error(`CSV Error for ${file}:`, err.message);
    return [];
  }
}

// 1. System Health & Status
app.get('/api/system-status', async (req, res) => {
  const status = {
    globalOrchestrator: 'DOWN',
    blockchain: 'DISABLED',
    cpuCluster: 'DOWN',
    gpuCluster: 'DOWN',
    timestamp: new Date()
  };

  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/clusters`, { timeout: 2000 });
    const clusters = response.data;
    status.globalOrchestrator = 'UP';
    // Blockchain is intentionally bypassed in this simplified version

    clusters.forEach(c => {
        if (c.cluster_type === 'cpu' && c.status === 'UP') status.cpuCluster = 'UP';
        if (c.cluster_type === 'gpu' && c.status === 'UP') status.gpuCluster = 'UP';
    });
  } catch (e) {
    console.error("Status Check Error:", e.message);
  }

  res.json(status);
});

// 2. Real Auction Data (Proxy from GO)
app.get('/api/auctions', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/auctions`);
    res.json(response.data);
  } catch (error) {
    res.json([]);
  }
});

// 3. Real Bids for a Workload (Proxy from GO)
app.get('/api/bids/:workload_id', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/bids/${req.params.workload_id}`);
    res.json(response.data);
  } catch (error) {
    res.json([]);
  }
});

// 4. Real Telemetry (Aggregated from GO)
app.get('/api/telemetry', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/telemetry`);
    const allTelemetry = response.data;
    
    const cpuMetrics = allTelemetry.filter(t => t.cluster_type === 'cpu').slice(0, 20);
    const gpuMetrics = allTelemetry.filter(t => t.cluster_type === 'gpu').slice(0, 20);

    res.json({
        cpu: cpuMetrics.reverse(),
        gpu: gpuMetrics.reverse()
    });
  } catch (error) {
    res.json({ cpu: [], gpu: [] });
  }
});

// 5. Blockchain Balances (Direct Proxy)
app.get('/api/balances', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/getBalances`);
    res.json({ raw: response.data });
  } catch (error) {
    res.status(500).json({ error: 'Failed to fetch balances', details: error.message });
  }
});

// 6. Registered Clusters (Dynamic discovery from GO)
app.get('/api/clusters', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/clusters`);
    res.json(response.data);
  } catch (error) {
    res.json([]);
  }
});

// 6.0 Orchestrator Logs
app.get('/api/logs', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/logs`);
    res.json(response.data);
  } catch (error) {
    res.json([]);
  }
});

// 6.0.1 Cluster Evaluations (Proxy from GO)
app.get('/api/evaluations', async (req, res) => {
  try {
    const { workload_id } = req.query;
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/evaluations`, {
      params: { workload_id }
    });
    res.json(response.data);
  } catch (error) {
    res.json([]);
  }
});

// 6.0.2 Generic DB Explorer (Direct DB Access)
app.get('/api/explorer/:db/:table', async (req, res) => {
  const { db, table } = req.params;
  const config = dbConfigs[db];
  if (!config) return res.status(404).json({ error: 'Database source not found' });

  // Whitelist to prevent arbitrary SQL
  const allowedTables = [
    'auctions', 'bids', 'orchestrator_logs', 'evaluations', 'registered_clusters', 'global_telemetry',
    'task_logs', 'workload_averages', 'workload_metrics_history'
  ];
  
  if (!allowedTables.includes(table)) {
    return res.status(403).json({ error: 'Table access not allowed' });
  }

  try {
    const rows = await queryDB(config, `SELECT * FROM ${table} ORDER BY 1 DESC LIMIT 100`);
    res.json(rows);
  } catch (err) {
    res.status(500).json({ error: 'DB Query failed', details: err.message });
  }
});

// 6.1 Workers for a Cluster (Proxy from GO)
app.get('/api/clusters/:cluster_id/workers', async (req, res) => {
  try {
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/clusters/${req.params.cluster_id}/workers`);
    res.json(response.data);
  } catch (error) {
    res.json([]);
  }
});

// 6.2 Start Auction (Proxy to GO)
app.get('/api/start-auction', async (req, res) => {
  try {
    const { workload_id, cpu_name, time, ip, workload_type } = req.query;
    const response = await axios.get(`${GLOBAL_ORCHESTRATOR_URL}/startAuction/${workload_id}`, {
      params: { cpu_name, time, ip, workload_type }
    });
    res.json(response.data);
  } catch (error) {
    res.status(500).json({ error: 'Failed to start auction', details: error.response?.data || error.message });
  }
});

// 7. Unified "Everything" Dashboard Data
app.get('/api/dashboard-summary', async (req, res) => {
  const [auctions, telemetry, status] = await Promise.all([
    axios.get(`http://localhost:${PORT}/api/auctions?limit=5`).then(r => r.data).catch(() => []),
    axios.get(`http://localhost:${PORT}/api/telemetry`).then(r => r.data).catch(() => ({ cpu: [], gpu: [] })),
    axios.get(`http://localhost:${PORT}/api/system-status`).then(r => r.data).catch(() => ({}))
  ]);

  res.json({
    latestAuctions: auctions,
    liveMetrics: {
        cpu: telemetry.cpu[telemetry.cpu.length - 1] || null,
        gpu: telemetry.gpu[telemetry.gpu.length - 1] || null
    },
    status
  });
});

app.listen(PORT, () => {
  console.log(`🚀 API Gate (Aggregator) running on port ${PORT}`);
  console.log(`🔗 Connected to Global DB (3306), CPU DB (3307), GPU DB (3308)`);
});
