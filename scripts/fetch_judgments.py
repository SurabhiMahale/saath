"""Download chosen Supreme Court judgments (PDF) from an open archive.

Run: python -m scripts.fetch_judgments
Source: https://registry.opendata.aws/indian-supreme-court-judgments/ (CC-BY-4.0, from eCourts).
Each year is one big .tar file, so we read only the file headers until we reach the PDF we want.
"""

import http.client
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOST = "indian-supreme-court-judgments.s3.amazonaws.com"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "judgments"

# name: (year, file name in the archive), found in the archive's yearly index
CASES = {
    "vishaka_1997": (1997, "S_1997_3_404_418"),
    "lalita_kumari_2013": (2013, "2013_14_713_802"),
    "arnesh_kumar_2014": (2014, "2014_8_128_143"),
    "hiral_harsora_2016": (2016, "2016_9_515_559"),
    "rajnesh_neha_2020": (2020, "2020_13_1093_1174"),
}


def read_range(conn: http.client.HTTPSConnection, path: str, start: int, size: int) -> bytes:
    for attempt in range(3):
        try:
            conn.request("GET", path, headers={"Range": f"bytes={start}-{start + size - 1}"})
            reply = conn.getresponse()
            body = reply.read()
            if reply.status == 206:
                return body
            raise OSError(f"HTTP {reply.status} for {path}")
        except (http.client.HTTPException, OSError):
            conn.close()  # reconnects on the next request
            if attempt == 2:
                raise
    raise RuntimeError("unreachable")


def download(name: str) -> str:
    target = OUT / f"{name}.pdf"
    if target.exists():
        return f"{name}: already downloaded"
    year, wanted = CASES[name]
    path = f"/data/tar/year={year}/english/english.tar"
    conn = http.client.HTTPSConnection(HOST, timeout=30)
    position = 0
    while True:
        header = read_range(conn, path, position, 512)
        file_name = header[:100].rstrip(b"\0").decode("utf-8", "replace")
        if not file_name:
            return f"{name}: NOT FOUND"
        size = int(header[124:136].strip(b"\0 "), 8)
        if wanted in file_name:
            data = read_range(conn, path, position + 512, size)
            if not data.startswith(b"%PDF") or len(data) != size:
                return f"{name}: FAILED, the download is not a complete PDF"
            target.write_bytes(data)
            return f"{name}: saved {size // 1024} KB"
        position += 512 + -(-size // 512) * 512  # files are padded to 512 bytes


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(len(CASES)) as pool:
        results = list(pool.map(download, CASES))
    print("\n".join(results))
    return int(any("NOT FOUND" in r or "FAILED" in r for r in results))


if __name__ == "__main__":
    sys.exit(main())
