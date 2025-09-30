#!/bin/bash
BASE_URL="http://localhost:3000"

# 1. Start an auction
echo "🚀 Starting auction..."
curl -s -X GET "$BASE_URL/startAuction/workload123?cpu_name=Intel-Xeon&time=1000&ip=10.0.0.0"
echo -e "\n"

# 2. Submit initial bids (will hang until auction ends)
echo "📥 Submitting bid from 10.0.0.1..."
curl -s -X GET "$BASE_URL/submitBids/workload123?cpu=Apple-M2&ip=10.0.0.1&location=New%20York" &
echo "📥 Submitting bid from 10.0.0.2..."
curl -s -X GET "$BASE_URL/submitBids/workload123?cpu=AMD-EPYC&ip=10.0.0.2&location=Berlin" &
echo "📥 Submitting bid from 10.0.0.3..."
curl -s -X GET "$BASE_URL/submitBids/workload123?cpu=Apple-M2&ip=10.0.0.3&location=Tokyo" &
sleep 20

# 3. Check balances
echo -e "\n💰 Checking balances..."
curl -s -X GET "$BASE_URL/getBalances"
echo -e "\n"

# 4. Check workload history
echo "📜 Getting workload history..."
curl -s -X GET "$BASE_URL/history/workload123"
echo -e "\n"

wait
