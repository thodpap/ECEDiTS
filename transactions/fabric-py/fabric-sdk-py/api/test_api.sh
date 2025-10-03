#!/bin/bash
BASE_URL="http://localhost:3000"

# 1. Start an auction
echo "🚀 Starting auction..."
curl -s -X GET "$BASE_URL/startAuction/workload123?cpu_name=ARM%20Phytium%20D3000%208%20Core%202500%20MHz&time=1000&ip=10.0.0.0"
echo -e "\n"

sleep 1

# 2. Submit initial bids (will hang until auction ends)
# echo "📥 Submitting bid from 10.0.0.1..."
# curl -s -X GET "$BASE_URL/submitBids/workload123?cpu=Apple%20M2%20Max%2012%20Core%203680%20MHz&ip=10.0.0.1&location=New%20York" &
# echo "📥 Submitting bid from 10.0.0.2..."
# curl -s -X GET "$BASE_URL/submitBids/workload123?cpu=Apple%20M2%20Pro%2010%20Core%203480%20MHz&ip=10.0.0.2&location=Berlin" &
# echo "📥 Submitting bid from 10.0.0.3..."
# curl -s -X GET "$BASE_URL/submitBids/workload123?cpu=AMD%20Turion%20II%20N550%20Dual-Core&ip=10.0.0.3&location=Tokyo" &
# sleep 22

python api/trigger_bids.py
