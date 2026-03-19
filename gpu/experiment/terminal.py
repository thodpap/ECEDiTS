import csv
import sys
import os
from ollama import chat
from ollama import ChatResponse

# Path to the CPU list CSV
CPU_CSV_PATH = '../cpu_study/cpu_list_clean.csv'

def load_cpu_list(csv_path):
    """Load CPU list from CSV file"""
    cpus = []
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                cpus.append(row)
    except Exception as e:
        print(f"Error loading CSV: {e}")
        sys.exit(1)
    return cpus

def filter_cpus(cpus, search_term):
    """Filter CPUs based on search term (lenient matching)"""
    if not search_term:
        return []
    
    search_term_lower = search_term.lower().strip()
    search_words = search_term_lower.split()
    
    filtered = []
    for cpu in cpus:
        cpu_name_lower = cpu['CPU Name'].lower()
        cpu_words = cpu_name_lower.split()
        
        # Match if ANY search word is found in ANY CPU name word or substring
        match = False
        for search_word in search_words:
            # Check if search word matches start of any CPU word or is a substring
            if any(cpu_word.startswith(search_word) or search_word in cpu_word 
                   for cpu_word in cpu_words):
                match = True
                break
            # Also check if search word is anywhere in the full CPU name
            if search_word in cpu_name_lower:
                match = True
                break
        
        if match:
            filtered.append(cpu)
    
    return filtered

def display_filtered_cpus(filtered_cpus, max_display=10):
    """Display filtered CPU list"""
    if not filtered_cpus:
        print("\n  No matches found")
        return
    
    print(f"\n  Found {len(filtered_cpus)} match(es):")
    for i, cpu in enumerate(filtered_cpus[:max_display]):
        print(f"    {i+1}. {cpu['CPU Name']} - Mark: {cpu['CPU Mark']}")
    
    if len(filtered_cpus) > max_display:
        print(f"    ... and {len(filtered_cpus) - max_display} more")

def get_live_input():
    """Get CPU name input with live filtering"""
    cpus = load_cpu_list(CPU_CSV_PATH)
    search_term = ""
    
    print("\n" + "="*60)
    print("CPU Real-Time Search & Score Lookup")
    print("="*60)
    print("\nType your CPU name (press Enter to search, Ctrl+C to exit):")
    print("─" * 60)
    
    try:
        # Try to use readchar for true character-by-character input
        try:
            import readchar
            while True:
                char = readchar.readchar()
                
                # Handle Enter key
                if char == '\r' or char == '\n':
                    if search_term:
                        return search_term, filter_cpus(cpus, search_term)
                    else:
                        print("\nPlease enter a CPU name")
                        continue
                
                # Handle backspace
                elif char == '\x7f' or char == '\b':  # DEL or backspace
                    if search_term:
                        search_term = search_term[:-1]
                        print(f"\r█ {search_term:<50}", end='', flush=True)
                        filtered = filter_cpus(cpus, search_term)
                        display_filtered_cpus(filtered)
                
                # Handle regular characters
                elif ord(char) >= 32:  # Printable characters
                    search_term += char
                    print(f"\r█ {search_term:<50}", end='', flush=True)
                    filtered = filter_cpus(cpus, search_term)
                    display_filtered_cpus(filtered)
        
        except ImportError:
            # Fallback to standard input if readchar not available
            print("(Using standard input - press Enter after typing)")
            search_term = input("█ ").strip()
            if search_term:
                filtered_cpus = filter_cpus(cpus, search_term)
                print(f"\nFound {len(filtered_cpus)} match(es):")
                for cpu in filtered_cpus[:10]:
                    print(f"  - {cpu['CPU Name']} - Mark: {cpu['CPU Mark']}")
                return search_term, filtered_cpus
    
    except KeyboardInterrupt:
        print("\n\nExiting...")
        sys.exit(0)

def convert_filtered_to_csv(filtered_cpus):
    """Convert filtered CPU list back to CSV string format"""
    if not filtered_cpus:
        return "CPU Name,CPU Mark\n"
    
    csv_content = "CPU Name,CPU Mark\n"
    for cpu in filtered_cpus:
        csv_content += f"{cpu['CPU Name']},{cpu['CPU Mark']}\n"
    
    return csv_content

def query_ollama_for_score(cpu_name, filtered_csv):
    """Query Ollama to find CPU score from filtered list"""
    print("\n" + "="*60)
    print("Querying LLM for CPU Score...")
    print("="*60 + "\n")
    
    prompt = f"""I need to find the CPU score for '{cpu_name}' from the following CPU benchmark list. 
Please extract and provide ONLY the CPU Mark score for this CPU, and explain what the score means.

Here is the CSV data with the benchmark list:
{filtered_csv}

Please find the match for '{cpu_name}' in this list and provide its score.
If there is not an exact match pick the closest you think it is ... Please consider the names logically and try to understand what cpu the name is for.
Dont assume the user is saying it perfectly to you..he may be inexperienced
The answer must be only "score : the number". Do not add anything else...i need the answer to be as small as this.
"""
    
    try:
        response: ChatResponse = chat(
            model='ministral-3:3b',
            messages=[
                {
                    'role': 'user',
                    'content': prompt,
                }
            ]
        )
        return response.message.content
    except Exception as e:
        return f"Error querying LLM: {e}"

def main():
    """Main program loop"""
    while True:
        try:
            # Get CPU name input with live filtering
            cpu_name, filtered_cpus = get_live_input()
            
            if not filtered_cpus:
                print("\n⚠ No CPUs found matching your search.")
                print("Try again with a different search term.\n")
                continue
            
            # Convert filtered CPUs to CSV format
            filtered_csv = convert_filtered_to_csv(filtered_cpus)
            
            # Query Ollama for the score
            result = query_ollama_for_score(cpu_name, filtered_csv)
            
            print("\n" + "─"*60)
            print("LLM Response:")
            print("─"*60)
            print(result)
            print("\n" + "="*60)
            
            # Ask if user wants to search again
            try:
                again = input("\nSearch for another CPU? (y/n): ").strip().lower()
                if again != 'y' and again != 'yes':
                    print("\nGoodbye!")
                    break
            except EOFError:
                break
        
        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
        except Exception as e:
            print(f"\nError: {e}")
            continue

if __name__ == "__main__":
    main()
