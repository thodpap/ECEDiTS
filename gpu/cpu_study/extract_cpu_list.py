import csv
import html
import re

# Path to the HTML file
HTML_FILE = "cpu_list.html"
# Output CSV file
CSV_FILE = "cpu_list_clean.csv"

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
    extract_cpu_data(HTML_FILE, CSV_FILE)
