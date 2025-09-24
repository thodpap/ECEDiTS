import os
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

# Load API key
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

cpu_name = "Intel Core i7-12650H"
prompt_file = "cpu_max_watt_prompt.txt"
workload_time_estimate = 120

# Step 1: Search Intel ARK
search_url = f"https://www.google.com/search?q={cpu_name}+site:ark.intel.com"
headers = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/127.0.0.0 Safari/537.36"
    )
}

resp = requests.get(search_url, headers=headers, timeout=20)
resp.raise_for_status()

# Step 2: Extract snippet of search results
soup = BeautifulSoup(resp.text, "html.parser")
results = "\n".join([r.get_text() for r in soup.select("h3, span")][:20])

# Step 3: Ask GPT to interpret
with open(prompt_file, "r", encoding="utf-8") as f:
    prompt = f.read()

prompt = prompt.format(cpu_name=cpu_name, results=results, workload_time_estimate=workload_time_estimate)

response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[
        {"role": "system", "content": "You are an expert CPU spec researcher."},
        {"role": "user", "content": prompt}
    ],
    temperature=0
)

print(response.choices[0].message.content)