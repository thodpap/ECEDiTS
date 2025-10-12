
import sys
import os
import json
from ortools.algorithms.python import knapsack_solver
import random
import time


def generate_data(size = 1000, max_value = 1000, max_weight = 100):
    dataset = {}
    # put the items in the dataset
    dataset["Items"] = [{"Value": random.randint(1, max_value), "Weight": random.randint(0, max_weight)} for _ in range(size)]
    # Save the extended dataset to a JSON file
    extended_file_path = f"knapsack_dataset_{size}.json"
    #create a new file with the extended dataset
    with open(extended_file_path, 'w') as file:
        json.dump(dataset, file)


def read_json_file(file_path):
    """Read JSON file."""
    with open(file_path, 'r') as file:
        data = json.load(file)
        return data

def solve():
    """Knapsack solver, this takes around 2 minutes to run locally, should be okay for using to test cpu monitoring"""

    # if len(sys.argv) != 3:
    #     print("Wrong number of args.\nUsage: python <script_name.py> <input_file.json> <Capacity>", file=sys.stdout)
    #     sys.exit(1)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_file = os.path.join(script_dir, "knapsack_dataset_500000.json")

    # Read JSON file
    data = read_json_file(input_file)
    # Create the solver
    solver = knapsack_solver.KnapsackSolver(
        knapsack_solver.KNAPSACK_MULTIDIMENSION_BRANCH_AND_BOUND_SOLVER,
        'knapsack')
    # Set the values and weights
    values = [item['Value'] for item in data.get('Items', [])]
    weights = [[item['Weight'] for item in data.get('Items', [])]]
    # Change this back to 1000000 in order to increase time to about 3-4 minutes
    capacities = [100000]

    assert (len(values) == len(weights[0]))


    # Solve the problem
    solver.init(values, weights, capacities)
    computed_value = solver.solve()
    # Print the solution
    # print(f"Total value: {computed_value}")
    packed_items = []
    packed_weights = []
    total_weight = 0
    for i in range(len(values)):
        if solver.best_solution_contains(i):
            packed_items.append(i)
            packed_weights.append(weights[0][i])
            total_weight += weights[0][i]
    # print(f"Packed items: {packed_items}")
    # print(f"Packed_weights: {packed_weights}")
    # print(f"Total weight: {total_weight}")
    # print the solution in json format
    solution = {"Total value": computed_value, "Packed items": packed_items, "Packed weights": packed_weights, "Total weight": total_weight}
    print("Solution found !")
    return json.dumps(solution, indent=4)


# generate_data(500000)
# if __name__ == '__main__':
#     main()

# if __name__ == "__main__":
#     start = time.time()
#     solve()
#     end = time.time()
#     print(f"Ececution took {end - start} seconds")
if __name__ == "__main__":
    import time
    start = time.time()
    print("Running knapsack solver workload...\n", flush=True)
    solution = solve()
    total = time.time() - start
    print(f"Workload completed in {total:.2f} seconds", flush=True)
    print(solution)