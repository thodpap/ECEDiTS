import os
import shutil

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(base_dir, "workload_dataset.json")
    dst = os.path.join(base_dir, "hardware_dataset.json")
    
    if not os.path.exists(src):
        print(f"Error: {src} not found. Run generate_synthetic_dataset.py first.")
        return
        
    shutil.copyfile(src, dst)
    print(f"✅ Copied synthetic workload dataset directly to {dst} for training.")

if __name__ == "__main__":
    main()
