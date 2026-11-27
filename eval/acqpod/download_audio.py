"""Download the acqpod episodes' mp3s from the Acquired RSS feed into eval/datasets/acqpod/audio/.

python -m eval.acqpod.download_audio [--dry-run]

For each QA episode, the metadata post_title (parenthetical parts removed) is matched to a feed <item>
<title>: first by equal title, then by "title starts with it" at a word boundary. A missing or ambiguous
match is reported and skipped, never guessed. The mp3 is the item's <enclosure url>. Each file is
written as <file_name>.mp3.part and renamed to <file_name>.mp3 as soon as its download finishes;
episodes whose <file_name>.mp3 already exists are skipped.
"""
import argparse
import csv
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEED_URL = "https://feeds.transistor.fm/acquired"
ROOT = Path("eval/datasets/acqpod")
AUDIO_DIR = ROOT / "audio"
HEADERS = {"User-Agent": "acqpod-eval-downloader"}


def _key(title: str) -> str:
    title = re.sub(r"\([^)]*\)", " ", title)
    return " ".join(title.split()).casefold()


def feed_items(xml_bytes: bytes) -> list[tuple[str, str]]:
    """(title, mp3 url) for each feed item that has an mp3 enclosure."""
    items = []
    for item in ET.fromstring(xml_bytes).iter("item"):
        enc = item.find("enclosure")
        url = enc.get("url", "") if enc is not None else ""
        if url.endswith(".mp3"):
            items.append((item.findtext("title", ""), url))
    return items


def match(post_title: str, items: list[tuple[str, str]]) -> list[tuple[str, str]]:
    k = _key(post_title)
    exact = [it for it in items if _key(it[0]) == k]
    if exact:
        return exact
    return [it for it in items if re.match(re.escape(k) + r"(?![\w'])", _key(it[0]))]


def episodes() -> list[tuple[str, str]]:
    """(file_name, post_title) for every episode that has QA questions, in QA order."""
    with open(ROOT / "acquired-qa-evaluation.csv", encoding="mac_roman", newline="") as f:
        names = list(dict.fromkeys(r["file_name"] for r in csv.DictReader(f)))
    with open(ROOT / "acquired_metadata.csv", encoding="utf-8", newline="") as f:
        titles = {r["file_name"]: r["post_title"] for r in csv.DictReader(f)}
    return [(n, titles[n]) for n in names]


def download(url: str, dest: Path) -> None:
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
        if total and done != total:
            raise IOError(f"incomplete download: {done} of {total} bytes")
    part.replace(dest)  # rename right after the download completes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="only show the title -> mp3 matches")
    args = ap.parse_args()

    req = urllib.request.Request(FEED_URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        items = feed_items(r.read())
    have = {p.stem for p in AUDIO_DIR.glob("*.mp3")}
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    failed = 0
    for name, title in episodes():
        if name in have:
            print(f"skip   {name} (already downloaded)", flush=True)
            continue
        found = match(title, items)
        if len(found) != 1:
            failed += 1
            print(f"ERROR  {name}: {len(found)} feed items match {title!r}: {[t for t, _ in found]}",
                  flush=True)
            continue
        feed_title, url = found[0]
        print(f"{'match ' if args.dry_run else 'get   '} {name} <- {feed_title!r} {url}", flush=True)
        if args.dry_run:
            continue
        try:
            download(url, AUDIO_DIR / f"{name}.mp3")
            size = (AUDIO_DIR / f"{name}.mp3").stat().st_size
            print(f"done   {name}.mp3 ({size / 2**20:.0f} MiB)", flush=True)
        except Exception as e:  # keep going; a rerun retries only the missing ones
            failed += 1
            print(f"ERROR  {name}: {e}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
