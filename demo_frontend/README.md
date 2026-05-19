# ECEDiTS Demo Frontend

This directory contains the visual console for the ECEDiTS ecosystem.

## Structure
- `/server`: Node.js Aggregator (BFF) that bridges the frontend with the distributed Python orchestrators.
- `/client`: Next.js (TypeScript) dashboard for real-time visualization.

## Prerequisites
- Node.js (v18+)
- Running ECEDiTS environment (Global Orchestrator, Clusters, etc.)

## Quick Start

### 1. Start the Aggregator Server
```bash
cd server
npm install
node index.js
```
The server will run on `http://localhost:4000`.

### 2. Start the Next.js Client
```bash
cd client
npm install
# For development
PORT=3001 npm run dev
# For production
npm run build
PORT=3001 npm run start
```
The dashboard will be available at `http://localhost:3001`.

## Features
- **Network Map**: SVG visualization of the GO -> Cluster -> Worker hierarchy.
- **Auction House**: Live feed of gRPC auctions and bidding status.
- **Live Telemetry**: Real-time charts for Power (Watts) and Thermal metrics.
- **Data Explorer**: Direct verification of the distributed database state.
