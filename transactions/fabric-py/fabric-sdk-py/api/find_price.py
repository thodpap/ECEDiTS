import os
from dotenv import load_dotenv
from openai import OpenAI

def find_cpu_score(cpu):
    load_dotenv("../../../.env")
    # print(os.path.abspath(os.path.join(os.path.dirname(__file__), "../cpu")))
    # return
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../cpu"))
    html_file = os.path.join(base_dir, "cpu_list.html")
    prompt_file = os.path.join(base_dir, "cpu_score_prompt.txt")

    with open(html_file, "r", encoding="utf-8") as f:
        html_content = f.read()

    with open(prompt_file, "r", encoding="utf-8") as f:
        prompt = f.read()

    response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[
        {"role": "system", "content": "You are a helpful assistant that extracts CPU benchmark scores."},
        {"role": "user", "content": prompt + "\n" + cpu},
        {"role": "user", "content": html_content[:100000]}  # send first chunk (avoid token limit)
    ],
    temperature=0
    )

    raw_score = response.choices[0].message.content.strip()
    clean_score = raw_score.replace(",", "").replace("*", "")  # remove commas and asterisks
    print(f"Score for cpu {cpu} is {clean_score}")
    return int(clean_score)


def find_kWH(location: str):
    electricity_prices = {
        "New York": 0.21,
        "Berlin": 0.35,
        "Tokyo": 0.28,
        "Mumbai": 0.10,
        "São Paulo": 0.15,
        "London": 0.30,
        "Sydney": 0.25,
        "Toronto": 0.18,
        "Cape Town,": 0.14,
        "Paris": 0.32,
    }
    return electricity_prices.get(location, 0.20)

def find_price(cpu_model : str, client_cpu: str, client_time: str, location: str):
    score_client = find_cpu_score(client_cpu)
    my_score = find_cpu_score(cpu_model)
    execution_time = float(client_time) * score_client / my_score
    total_price = execution_time * find_kWH(location)
    return total_price


if __name__ == "__main__":
    find_cpu_score("12th Gen Intel Core i7-12650H")
    find_cpu_score("12th Gen Intel Core i7-12650H")
    find_cpu_score("12th Gen Intel Core i7-12650H")

    find_cpu_score("AMD Turion II N550 Dual-Core")
    find_cpu_score("AMD Turion II N550 Dual-Core")
    find_cpu_score("AMD Turion II N550 Dual-Core")

    find_cpu_score("Apple M2 Max 12 Core 3680 MHz")
    find_cpu_score("Apple M2 Max 12 Core 3680 MHz")
    find_cpu_score("Apple M2 Max 12 Core 3680 MHz")