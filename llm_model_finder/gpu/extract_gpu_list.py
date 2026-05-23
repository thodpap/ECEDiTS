import csv
import html
import re
import urllib.error
import urllib.request
from pathlib import Path
import os

# Set paths relative to this script in llm_model_finder/gpu/
SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "../../score_extraction_benchmarks/benchmarks_source/nanoreview"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SOURCE_PAGES = {
    "desktop_gpu_nanoreview.html": "https://nanoreview.net/en/gpu-list/desktop-graphics-rating",
    "laptop_gpu_nanoreview.html": "https://nanoreview.net/en/gpu-list/laptop-graphics-rating"
}


def strip_tags(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_header(raw: str) -> str:
    text = strip_tags(raw).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_table(html_text: str):
    table_match = re.search(
        r"<table[^>]*class=\"table-list sortable\"[^>]*>(.*?)</table>",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not table_match:
        return None, None

    table_html = table_match.group(1)

    head_match = re.search(r"<thead[^>]*>(.*?)</thead>", table_html, flags=re.IGNORECASE | re.DOTALL)
    body_match = re.search(r"<tbody[^>]*>(.*?)</tbody>", table_html, flags=re.IGNORECASE | re.DOTALL)
    if not head_match or not body_match:
        return None, None

    header_cells = re.findall(r"<th[^>]*>(.*?)</th>", head_match.group(1), flags=re.IGNORECASE | re.DOTALL)
    rows_html = re.findall(r"<tr[^>]*>(.*?)</tr>", body_match.group(1), flags=re.IGNORECASE | re.DOTALL)

    return header_cells, rows_html


def parse_row_cells(row_html: str):
    return re.findall(r"(<td[^>]*>.*?</td>)", row_html, flags=re.IGNORECASE | re.DOTALL)


def extract_data_sort(cell_html: str):
    match = re.search(r'data-sort="([^"]*)"', cell_html, flags=re.IGNORECASE)
    if not match:
        return None
    return html.unescape(match.group(1)).strip()


def extract_link_text(cell_html: str):
    match = re.search(r"<a[^>]*>(.*?)</a>", cell_html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    return strip_tags(match.group(1))


def detect_page_type(normalized_headers):
    has_gpu = any(h == "gpu" or " gpu" in h or "gpu " in h for h in normalized_headers)
    has_geekbench = any("geekbench" in h for h in normalized_headers)
    has_single = any("single core" in h for h in normalized_headers)
    has_multi = any("multi core" in h for h in normalized_headers)

    if has_gpu and has_geekbench:
        return "gpu"
    if has_single and has_multi:
        return "cpu"
    return None


def find_col(headers, keyword):
    for i, h in enumerate(headers):
        if keyword in h:
            return i
    return None


def convert_file(html_path: Path):
    html_text = html_path.read_text(encoding="utf-8", errors="ignore")
    header_cells, rows_html = extract_table(html_text)
    if not header_cells or not rows_html:
        return None

    normalized_headers = [normalize_header(h) for h in header_cells]
    page_type = detect_page_type(normalized_headers)
    if not page_type:
        return None

    if page_type == "gpu":
        name_idx = find_col(normalized_headers, "gpu")
        geek_idx = find_col(normalized_headers, "geekbench")
        if name_idx is None or geek_idx is None:
            return None

        out_rows = []
        for row_html in rows_html:
            cells = parse_row_cells(row_html)
            if len(cells) <= max(name_idx, geek_idx):
                continue

            name = extract_link_text(cells[name_idx])
            geekbench = extract_data_sort(cells[geek_idx]) or strip_tags(cells[geek_idx])
            if name:
                out_rows.append([name, geekbench])

        out_path = html_path.with_name(f"{html_path.stem}.csv")
        with out_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["gpu_name", "geekbench_opencl"])
            writer.writerows(out_rows)
        return out_path

    name_idx = find_col(normalized_headers, "cpu")
    single_idx = find_col(normalized_headers, "single core")
    multi_idx = find_col(normalized_headers, "multi core")
    if name_idx is None or single_idx is None or multi_idx is None:
        return None

    out_rows = []
    for row_html in rows_html:
        cells = parse_row_cells(row_html)
        if len(cells) <= max(name_idx, single_idx, multi_idx):
            continue

        name = extract_link_text(cells[name_idx])
        single_core = extract_data_sort(cells[single_idx]) or strip_tags(cells[single_idx])
        multi_core = extract_data_sort(cells[multi_idx]) or strip_tags(cells[multi_idx])
        if name:
            out_rows.append([name, single_core, multi_core])

    out_path = html_path.with_name(f"{html_path.stem}.csv")
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["cpu_name", "single_core", "multi_core"])
        writer.writerows(out_rows)
    return out_path


def download_file(url: str, destination: Path):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Referer": "https://nanoreview.net/",
            "Upgrade-Insecure-Requests": "1",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            destination.write_bytes(response.read())
            print(f"Downloaded {destination.name}")
    except urllib.error.HTTPError as error:
        if error.code == 403 and destination.exists():
            print(f"Skipping download for {destination.name}: NanoReview returned 403, using local file")
            return
        raise

def download_all_html_files(base_dir: Path):
    for file_name, url in SOURCE_PAGES.items():
        download_file(url, base_dir / file_name)


def main():
    base_dir = DATA_DIR
    download_all_html_files(base_dir)
    html_files = sorted(base_dir.glob("*.html"))

    created = []
    for html_file in html_files:
        out_path = convert_file(html_file)
        if out_path is not None:
            created.append(out_path.name)

    for name in created:
        print(f"Created/Updated: {name}")


if __name__ == "__main__":
    main()
