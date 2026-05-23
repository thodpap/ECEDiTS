/**
 * ECEDiTS Frontend Configuration
 * This file centralizes the connection settings for the dashboard.
 */

// Use window.location.hostname to allow the dashboard to work both on localhost 
// and when accessed over the network without hardcoding IPs.
export const AGGREGATOR_HOST = typeof window !== 'undefined' ? window.location.hostname : 'localhost';
export const AGGREGATOR_PORT = 4000;
export const API_BASE_URL = `http://${AGGREGATOR_HOST}:${AGGREGATOR_PORT}`;

console.log(`[Config] Dashboard targeting API at: ${API_BASE_URL}`);
