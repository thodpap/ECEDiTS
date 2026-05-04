#!/bin/bash
set -e

# Initialize MariaDB data directory if not already initialized
if [ ! -d "/var/lib/mysql/mysql" ]; then
    echo "Initializing MariaDB data directory..."
    mysql_install_db --user=mysql --datadir=/var/lib/mysql
fi

# Start MariaDB service
echo "Starting MariaDB..."
service mariadb start

# Wait for MariaDB to start
until mysqladmin ping >/dev/null 2>&1; do
    echo "Waiting for MariaDB..."
    sleep 2
done

# Initialize Database and Tables
echo "Initializing Database..."
mysql -e "CREATE DATABASE IF NOT EXISTS localOrchestratorDB;"
mysql -e "USE localOrchestratorDB; CREATE TABLE IF NOT EXISTS task_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workload_id VARCHAR(255),
    worker_ip VARCHAR(255),
    status VARCHAR(50),
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);"
mysql -e "USE localOrchestratorDB; CREATE TABLE IF NOT EXISTS workload_averages (
    workload_id VARCHAR(255) PRIMARY KEY,
    avg_watts DOUBLE,
    avg_temp DOUBLE,
    avg_cores DOUBLE,
    duration DOUBLE,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);"
mysql -e "USE localOrchestratorDB; CREATE TABLE IF NOT EXISTS workload_metrics_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workload_id VARCHAR(255),
    watts DOUBLE,
    temp DOUBLE,
    cores_used DOUBLE,
    cpu_util DOUBLE,
    mem_util DOUBLE,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX (workload_id)
);"

# Start Ollama server in background
echo "Starting Ollama server..."
export OLLAMA_HOST=0.0.0.0:11434
ollama serve > /app/ollama.log 2>&1 &

# Wait for Ollama to be ready
echo "Waiting for Ollama to be ready..."
until curl -s http://localhost:11434/api/tags > /dev/null; do
    sleep 2
done

# Start Local Orchestrator brain in foreground (uvicorn is blocking)
# We pull the model in the background so the API starts immediately
echo "Starting Local Orchestrator brain..."
(
    echo "Ensuring model ${OLLAMA_MODEL:-ministral-3:3b} is ready (background)..."
    ollama pull ${OLLAMA_MODEL:-ministral-3:3b}
) &

python3 local_orchestrator.py
