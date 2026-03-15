import os
import requests
from dotenv import load_dotenv
from openai import OpenAI
from bs4 import BeautifulSoup

# Load API key from .env
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Step 1: Download PassMark HTML
url = "https://www.cpubenchmark.net/cpu_list.php"
html_file = "cpu_list.html" 
prompt_file = "cpu_score_prompt.txt"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/127.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.cpubenchmark.net/"
}

print(f"Downloading {url} ...")
resp = requests.get(url, headers=headers, timeout=30)
resp.raise_for_status()  # should no longer throw 403

with open(html_file, "w", encoding="utf-8") as f:
    f.write(resp.text)
print(f"Saved to {html_file}")

# Step 2: Read HTML back into memory
with open(html_file, "r", encoding="utf-8") as f:
    html_content = f.read()

soup = BeautifulSoup(html_content, "html.parser")
results = []
for row in soup.find_all("tr"):
    cells = row.find_all("td")
    if not cells:
        continue
    if len(cells) < 2:
        continue
    cpu_name = cells[0].get_text(strip=True)     # CPU name in first cell
    cpu_value = cells[1].get_text(strip=True)    # First number in second cell
    results.append(f"{cpu_name}: {cpu_value}")

content = "\n".join(results)

# Step 3: Ask GPT-4.1 to extract CPU Mark
cpu_name = "12th Gen Intel Core i7-12650H"

with open(prompt_file, "r", encoding="utf-8") as f:
    prompt = f.read()
    

response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[
        {"role": "system", "content": "You are a helpful assistant that extracts CPU benchmark scores."},
        {"role": "user", "content": prompt + "\n" + cpu_name},
        {"role": "user", "content": content}  # send first chunk (avoid token limit)
    ],
    temperature=0
)

print("\n=== CPU Mark Result ===")
print(response.choices[0].message.content)
