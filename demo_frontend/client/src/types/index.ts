export interface SystemStatus {
  globalOrchestrator: 'UP' | 'DOWN';
  blockchain: 'UP' | 'DOWN' | 'UNKNOWN';
  cpuCluster: 'UP' | 'DOWN';
  gpuCluster: 'UP' | 'DOWN';
  timestamp: string;
}

export interface Auction {
  workload_id: string;
  status: 'active' | 'completed' | 'cancelled';
  start_time: string;
  winner?: string;
  bid_price?: number;
  final_price?: number;
  resource_type: 'cpu' | 'gpu';
}

export interface TelemetryData {
  timestamp: string;
  watts: number;
  temp: number;
  cpu_util: number;
  mem_util: number;
}

export interface OrchestratorLog {
  id: number;
  sender: string;
  message: string;
  level: string;
  timestamp: string;
}
