#!/bin/bash
set -e

# Initialize MariaDB data directory if not already initialized
if [ ! -d "/var/lib/mysql/mysql" ]; then
    echo "Initializing MariaDB data directory..."
    mysql_install_db --user=mysql --datadir=/var/lib/mysql
fi

# Start MariaDB service
echo "Starting MariaDB..."
service mariadb start || /usr/bin/mysqld_safe --user=mysql &

# Wait for MariaDB to start with a timeout
MAX_RETRIES=30
RETRIES=0
until mysqladmin ping >/dev/null 2>&1 || [ $RETRIES -eq $MAX_RETRIES ]; do
    echo "Waiting for MariaDB ($RETRIES/$MAX_RETRIES)..."
    sleep 2
    RETRIES=$((RETRIES + 1))
done

if [ $RETRIES -eq $MAX_RETRIES ]; then
    echo "❌ MariaDB failed to start. Printing logs..."
    cat /var/log/mysql/error.log || echo "No logs found."
fi

# Initialize Database and Tables
# Initialize Database and Tables
echo "Initializing Database..."
# Allow root login via password (needed for mysql-connector-python)
# We try multiple ways to ensure root can log in without socket restrictions
mysql -e "ALTER USER 'root'@'localhost' IDENTIFIED BY '';" || true
mysql -e "CREATE USER IF NOT EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '';" || true
mysql -e "GRANT ALL PRIVILEGES ON *.* TO 'root'@'localhost' WITH GRANT OPTION;" || true
mysql -e "GRANT ALL PRIVILEGES ON *.* TO 'root'@'127.0.0.1' WITH GRANT OPTION;" || true
mysql -e "FLUSH PRIVILEGES;"

mysql -e "CREATE DATABASE IF NOT EXISTS auctionDB;"
mysql -e "USE auctionDB; CREATE TABLE IF NOT EXISTS auctions (
    workload_id VARCHAR(255) PRIMARY KEY, 
    status VARCHAR(50), 
    start_time DATETIME DEFAULT CURRENT_TIMESTAMP, 
    initiator_cpu VARCHAR(255), 
    initiator_resource VARCHAR(50), 
    server_ip VARCHAR(50), 
    initiator_location VARCHAR(255), 
    winner VARCHAR(255), 
    bid_price DOUBLE, 
    final_price DOUBLE
);"
mysql -e "USE auctionDB; CREATE TABLE IF NOT EXISTS bids (
    id INT AUTO_INCREMENT PRIMARY KEY, 
    workload_id VARCHAR(255), 
    bidder_ip VARCHAR(255), 
    price DOUBLE, 
    expected_kW DOUBLE, 
    expected_time VARCHAR(255), 
    cpu_model VARCHAR(255), 
    resource_type VARCHAR(50), 
    location VARCHAR(255), 
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (workload_id) REFERENCES auctions(workload_id)
);"
mysql -e "USE auctionDB; CREATE TABLE IF NOT EXISTS global_telemetry (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_ip VARCHAR(255),
    cluster_type VARCHAR(50),
    workload_id VARCHAR(255),
    watts DOUBLE,
    temp DOUBLE,
    cores_used DOUBLE,
    cpu_util DOUBLE,
    mem_util DOUBLE,
    timestamp DATETIME,
    collected_at DATETIME DEFAULT CURRENT_TIMESTAMP
);"
# Ensure cluster_type column exists if table was created by older version
mysql -e "USE auctionDB; ALTER TABLE global_telemetry ADD COLUMN IF NOT EXISTS cluster_type VARCHAR(50) AFTER cluster_ip;"

mysql -e "USE auctionDB; CREATE TABLE IF NOT EXISTS registered_clusters (

    cluster_id VARCHAR(255) PRIMARY KEY,
    cluster_type VARCHAR(50),
    orchestrator_ip VARCHAR(50),
    port INT,
    last_seen DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);"

mysql -e "USE auctionDB; CREATE TABLE IF NOT EXISTS orchestrator_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sender VARCHAR(255),
    message TEXT,
    level VARCHAR(50),
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);"

mysql -e "USE auctionDB; CREATE TABLE IF NOT EXISTS evaluations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workload_id VARCHAR(255),
    cluster_id VARCHAR(255),
    worker_url VARCHAR(255),
    model VARCHAR(255),
    price DOUBLE,
    expected_kW DOUBLE,
    expected_time DOUBLE,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);"

mkdir -p workload_results

# Start gRPC server in the background
echo "Starting gRPC server..."
python3 server.py &

# Start FastAPI server in the foreground
echo "Starting FastAPI server..."
python3 api.py
