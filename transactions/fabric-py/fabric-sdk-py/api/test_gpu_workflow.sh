#!/bin/sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

BASE_URL="${BASE_URL:-http://localhost:3000}"
WORKLOAD_ID="${WORKLOAD_ID:-gpu_workload123}"
CLIENT_MODEL="${CLIENT_MODEL:-nvidia rtx 3050 mobile}"
CLIENT_TIME="${CLIENT_TIME:-870}"
CLIENT_IP="${CLIENT_IP:-10.0.0.0}"
AUCTION_WAIT_SECONDS="${AUCTION_WAIT_SECONDS:-120}"
WORKLOAD_IMAGE="${WORKLOAD_IMAGE:-ecedits/gpu-workload:latest}"
GPU_WORKLOAD_CONTEXT="${GPU_WORKLOAD_CONTEXT:-${SCRIPT_DIR}/../test/fixtures/gpu_workload}"
SHOW_HISTORY="${SHOW_HISTORY:-0}"
GPU_NODES="gpu_node1 gpu_node2"
GPU_WORKLOAD_SECONDS="${GPU_WORKLOAD_SECONDS:-30}"
GPU_WORKLOAD_MATRIX_SIZE="${GPU_WORKLOAD_MATRIX_SIZE:-6144}"
GPU_WARMUP_ITERS="${GPU_WARMUP_ITERS:-4}"
GPU_BLOCK_ITERS="${GPU_BLOCK_ITERS:-8}"
GPU_MONITOR_INTERVAL_SECONDS="${GPU_MONITOR_INTERVAL_SECONDS:-1.0}"

if [ ! -d "${GPU_WORKLOAD_CONTEXT}" ]; then
  echo "GPU workload context not found: ${GPU_WORKLOAD_CONTEXT}" >&2
  exit 1
fi

echo "[0/4] Building GPU workload image (${WORKLOAD_IMAGE})"
if ! docker build -t "${WORKLOAD_IMAGE}" "${GPU_WORKLOAD_CONTEXT}"; then
  echo "Build failed with current Docker builder. Retrying with legacy builder..." >&2
  DOCKER_BUILDKIT=0 docker build -t "${WORKLOAD_IMAGE}" "${GPU_WORKLOAD_CONTEXT}"
fi

echo "[1/4] Starting GPU auction for ${WORKLOAD_ID}"
curl -s -G "${BASE_URL}/startAuction/${WORKLOAD_ID}" \
  --data-urlencode "cpu_name=${CLIENT_MODEL}" \
  --data-urlencode "time=${CLIENT_TIME}" \
  --data-urlencode "ip=${CLIENT_IP}" \
  --data-urlencode "workload_type=gpu"
printf "\n\n"

echo "[2/4] Triggering GPU worker bids"
for node in ${GPU_NODES}; do
  if ! docker ps --format '{{.Names}}' | grep -qx "${node}"; then
    echo "Container ${node} is not running. Start compose first." >&2
    exit 1
  fi

  echo "  - starting worker in ${node}"
  docker exec "${node}" sh -lc "WORKLOAD_ID='${WORKLOAD_ID}' WORKLOAD_IMAGE='${WORKLOAD_IMAGE}' GPU_WORKLOAD_SECONDS='${GPU_WORKLOAD_SECONDS}' GPU_WORKLOAD_MATRIX_SIZE='${GPU_WORKLOAD_MATRIX_SIZE}' GPU_WARMUP_ITERS='${GPU_WARMUP_ITERS}' GPU_BLOCK_ITERS='${GPU_BLOCK_ITERS}' GPU_MONITOR_INTERVAL_SECONDS='${GPU_MONITOR_INTERVAL_SECONDS}' python3 /app/worker.py || WORKLOAD_ID='${WORKLOAD_ID}' WORKLOAD_IMAGE='${WORKLOAD_IMAGE}' GPU_WORKLOAD_SECONDS='${GPU_WORKLOAD_SECONDS}' GPU_WORKLOAD_MATRIX_SIZE='${GPU_WORKLOAD_MATRIX_SIZE}' GPU_WARMUP_ITERS='${GPU_WARMUP_ITERS}' GPU_BLOCK_ITERS='${GPU_BLOCK_ITERS}' GPU_MONITOR_INTERVAL_SECONDS='${GPU_MONITOR_INTERVAL_SECONDS}' python /app/worker.py" &
done

echo "[3/4] Waiting ${AUCTION_WAIT_SECONDS}s for auction completion"
sleep "${AUCTION_WAIT_SECONDS}"

echo "[4/4] Checking balances"
printf "\nBalances:\n"
curl -s -X GET "${BASE_URL}/getBalances"

if [ "${SHOW_HISTORY}" = "1" ]; then
  printf "\n\nHistory (%s):\n" "${WORKLOAD_ID}"
  curl -s -X GET "${BASE_URL}/history/${WORKLOAD_ID}"
else
  printf "\n\nHistory output skipped (SHOW_HISTORY=%s).\n" "${SHOW_HISTORY}"
  printf "To print it, run with SHOW_HISTORY=1.\n"
fi
printf "\n"
