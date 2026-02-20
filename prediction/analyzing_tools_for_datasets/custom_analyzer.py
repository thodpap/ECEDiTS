import pandas
import os

input_csv = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'job_table.csv')
# Blueprint for CSV Analysis
# 1. Load the CSV file using pandas.read_csv()
# 2. Display basic info: shape, columns, data types, null values
# 3. Generate summary statistics (mean, median, std, min, max)
# 4. Analyze categorical columns: value counts, unique values
# 5. Check for missing data and handle accordingly
# 6. Identify outliers in numerical columns
# 7. Create visualizations (histograms, box plots, correlations)
# 8. Generate insights and patterns from the data
# 9. Export analysis results to a report or new CSV file

df = pandas.read_csv(input_csv)
print("The column names are these : " , df.columns)


print("# This is now a part in where we will analyze how this dataset is rigged!")

mem_underproblem = mem_overproblem = 0 
core_underproblem = core_overproblem = 0 
gpu_underproblem = gpu_overproblem = 0
node_underproblem = node_overproblem = 0 
mem_perfect = core_perfect = gpu_perfect = node_perfect = 0 
for index, row in df.iterrows():
    
    if row['num_cores_alloc'] > row['num_cores_req']:
        core_overproblem += 1
    elif row['num_cores_alloc'] < row['num_cores_req']:
        core_underproblem += 1
    else :
        core_perfect += 1
            
    if row['mem_alloc'] > row['mem_req']:
        mem_overproblem += 1
    elif row['mem_alloc'] < row['mem_req']:
        mem_underproblem += 1
    else :
        mem_perfect += 1
        
    if row['num_gpus_alloc'] > row['num_gpus_req']:
        gpu_overproblem += 1
    elif row['num_gpus_alloc'] < row['num_gpus_req']:
        gpu_underproblem += 1
    else :
        gpu_perfect += 1
    
    if row['num_nodes_alloc'] > row['num_nodes_req']:
        node_overproblem += 1
    elif row['num_nodes_alloc'] < row['num_nodes_req']:
        node_underproblem += 1
    else :
        node_perfect += 1
    
print("From the dataset: ")
print(f"Memory: {mem_overproblem} jobs over-allocated, {mem_underproblem} under-allocated, {mem_perfect} perfect")
print(f"Cores: {core_overproblem} jobs over-allocated, {core_underproblem} under-allocated, {core_perfect} perfect")
print(f"GPUs: {gpu_overproblem} jobs over-allocated, {gpu_underproblem} under-allocated, {gpu_perfect} perfect")
print(f"Nodes: {node_overproblem} jobs over-allocated, {node_underproblem} under-allocated, {node_perfect} perfect")