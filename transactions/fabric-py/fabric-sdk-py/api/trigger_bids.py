import subprocess

nodes = ["node1", "node2", "node3"]

for node in nodes:
    print(f"🚀 Starting bid from {node}")
    subprocess.Popen(["docker", "exec", node, "python", "/app/worker.py"])
