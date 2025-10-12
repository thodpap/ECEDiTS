FROM python:3.11-slim

# docker build -t knapsack-solver:latest solver/
WORKDIR /app
COPY solver.py knapsack_dataset_500000.json /app/

RUN pip install ortools

ENTRYPOINT ["python", "solver.py"]