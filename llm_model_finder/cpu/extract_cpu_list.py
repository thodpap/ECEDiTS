import csv
import html
import re
from pathlib import Path
import os
import requests

# Set paths relative to this script in llm_model_finder/cpu/
SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "../../score_extraction_benchmarks/benchmarks_source/passmark"
DATA_DIR.mkdir(parents=True, exist_ok=True)

HTML_FILE = DATA_DIR / "cpu_list.html"
CSV_FILE = DATA_DIR / "cpu_benchmark_list.csv"
SOURCE_URL = "https://www.cpubenchmark.net/cpu-list/all"

TABLE_RE = re.compile(
    r'<table[^>]*\bid=["\']cputable["\'][^>]*>(.*?)</table>',
    flags=re.IGNORECASE | re.DOTALL,
)
ROW_RE = re.compile(
    r'<tr[^>]*\bid=["\']cpu\d+["\'][^>]*>(.*?)</tr>',
    flags=re.IGNORECASE | re.DOTALL,
)
TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", flags=re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(raw_html: str) -> str:
    text = TAG_RE.sub("", raw_html)
    text = html.unescape(text)
    return " ".join(text.split())


def _clean_cpu_mark(mark_text: str) -> str:
    # Keep only digits so values like "5,830" become "5830".
    digits = re.sub(r"[^0-9]", "", mark_text)
    return digits


def download_cpu_list(html_file: Path):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/127.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.cpubenchmark.net/",
    }

    print(f"Downloading from {SOURCE_URL}...")
    response = requests.get(SOURCE_URL, headers=headers, timeout=30)
    response.raise_for_status()

    html_file.write_text(response.text, encoding="utf-8")
    print(f"Downloaded {html_file.name}")


def extract_cpu_data(html_file, csv_file):
    with open(html_file, "r", encoding="utf-8") as f:
        raw_html = f.read()

    table_match = TABLE_RE.search(raw_html)
    table_html = table_match.group(1) if table_match else raw_html

    rows = ROW_RE.findall(table_html)
    data = []
    for row in rows:
        cols = TD_RE.findall(row)
        if len(cols) < 2:
            continue

        cpu_name = _strip_tags(cols[0])
        cpu_mark = _clean_cpu_mark(_strip_tags(cols[1]))

        if cpu_name and cpu_mark:
            data.append([cpu_name, cpu_mark])

    # Write to CSV
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["CPU Name", "CPU Mark"])
        writer.writerows(data)
    print(f"Extracted {len(data)} CPUs to {csv_file}")

if __name__ == "__main__":
    download_cpu_list(HTML_FILE)
    extract_cpu_data(HTML_FILE, CSV_FILE)
