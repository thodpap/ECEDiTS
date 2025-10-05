FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir requests psutil ortools

# Copy worker script into container
COPY worker.py /app/worker.py
COPY solver.py /app/solver.py
COPY knapsack_dataset_1000.json /app/knapsack_dataset_1000.json
COPY knapsack_dataset_10000.json /app/knapsack_dataset_10000.json
COPY vrpSolver.py /app/vrpSolver.py
COPY locations1.json /app/locations1.json

# CMD ["tail", "-f", "/dev/null"]
