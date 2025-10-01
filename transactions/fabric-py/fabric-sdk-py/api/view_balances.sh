#!/bin/bash
BASE_URL="http://localhost:3000"

# 3. Check balances
echo -e "\n💰 Checking balances..."
curl -s -X GET "$BASE_URL/getBalances"
echo -e "\n"
sleep 2

# 4. Check workload history
echo "📜 Getting workload history..."
curl -s -X GET "$BASE_URL/history/workload123"
echo -e "\n"

wait