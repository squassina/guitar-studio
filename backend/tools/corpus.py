"""Test corpus with ground truth for the sync and chord spikes (P0-5).

Files are downloaded from the official sources into <repo>/testdata, which is
kept out of git and of the Docker image. Licenses are recorded per track in
testdata/manifest.json; audio is never redistributed by this project.

Run from backend/:
    uv run python -m tools.corpus fetch [jamendolyrics] [guitarset]
    uv run python -m tools.corpus remove [jamendolyrics] [guitarset]   # no args: all
    uv run python -m tools.corpus status
"""

import argparse
import csv
import hashlib
import io
import json
import shutil
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2] / "testdata"

# Pinned so the ground truth cannot change under the spikes.
JAMENDO_SHA = "f093b7a74e034deac21eb5ea3fc40769b29c35b0"
JAMENDO_RAW = f"https://raw.githubusercontent.com/f90/jamendolyrics/{JAMENDO_SHA}/"
GUITARSET_RECORD = "https://zenodo.org/api/records/3371780"  # v1.1.0, CC BY 4.0
GUITARSET_ZIPS = ("annotation.zip", "audio_mono-mic.zip")

SOURCES = ("jamendolyrics", "guitarset")
Track = dict[str, Any]


def normalize_license(raw: str) -> str:
    """'BY-ND', 'CC  BY-NC-SA' -> 'CC BY-ND', 'CC BY-NC-SA'."""
    return "CC " + " ".join(raw.split()).removeprefix("CC ").strip()


def parse_jamendo(csv_text: str) -> list[Track]:
    tracks = []
    for row in csv.DictReader(io.StringIO(csv_text)):
        stem = row["Filepath"].removesuffix(".mp3")
        tracks.append(
            {
                "id": f"jamendolyrics/{stem}",
                "source": "jamendolyrics",
                "artist": row["Artist"],
                "title": row["Title"],
                "language": row["Language"],
                "license": normalize_license(row["LicenseType"]),
                "url": row["URL"],
                "audio": f"jamendolyrics/mp3/{row['Filepath']}",
                "lyrics": f"jamendolyrics/lyrics/{stem}.txt",
                "lines": f"jamendolyrics/annotations/lines/{stem}.csv",
                "words": f"jamendolyrics/annotations/words/{stem}.csv",
            }
        )
    return tracks


def download(url: str, dest: Path, md5: str | None = None) -> None:
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    digest = hashlib.md5()  # noqa: S324 - integrity check against Zenodo's published md5
    with urllib.request.urlopen(url) as resp, part.open("wb") as out:  # noqa: S310 - fixed https URLs
        while chunk := resp.read(1 << 20):
            digest.update(chunk)
            out.write(chunk)
    if md5 and digest.hexdigest() != md5:
        part.unlink()
        raise RuntimeError(f"md5 mismatch for {url}")
    part.rename(dest)


def fetch_jamendo(root: Path) -> list[Track]:
    with urllib.request.urlopen(JAMENDO_RAW + "JamendoLyrics.csv") as resp:  # noqa: S310
        tracks = parse_jamendo(resp.read().decode())
    for i, t in enumerate(tracks, 1):
        print(f"jamendolyrics {i}/{len(tracks)} {t['artist']} - {t['title']}")
        for key in ("audio", "lyrics", "lines", "words"):
            rel = t[key].removeprefix("jamendolyrics/")
            download(JAMENDO_RAW + urllib.parse.quote(rel), root / t[key])
    return tracks


def fetch_guitarset(root: Path) -> list[Track]:
    base = root / "guitarset"
    with urllib.request.urlopen(GUITARSET_RECORD) as resp:  # noqa: S310
        files = {f["key"]: f for f in json.load(resp)["files"]}
    for name in GUITARSET_ZIPS:
        zip_path = base / "_zips" / name
        print(f"guitarset {name} ({files[name]['size'] // 2**20} MiB)")
        download(
            files[name]["links"]["self"], zip_path, files[name]["checksum"].removeprefix("md5:")
        )
        # Only "comp" (strummed accompaniment) excerpts carry chords worth testing.
        with zipfile.ZipFile(zip_path) as zf:
            for member in zf.namelist():
                if member.endswith(("_comp.jams", "_comp_mic.wav")):
                    target = base / ("annotation" if member.endswith(".jams") else "audio")
                    target.mkdir(parents=True, exist_ok=True)
                    (target / Path(member).name).write_bytes(zf.read(member))
    shutil.rmtree(base / "_zips")

    tracks = []
    for jams in sorted((base / "annotation").glob("*_comp.jams")):
        stem = jams.stem
        tracks.append(
            {
                "id": f"guitarset/{stem}",
                "source": "guitarset",
                "artist": "GuitarSet (Xi et al., ISMIR 2018)",
                "title": stem,
                "license": "CC BY 4.0",
                "url": "https://zenodo.org/records/3371780",
                "audio": f"guitarset/audio/{stem}_mic.wav",
                "chords": f"guitarset/annotation/{jams.name}",
            }
        )
    if not tracks:
        raise RuntimeError("no *_comp.jams found in GuitarSet archive; layout changed?")
    return tracks


def load_manifest(root: Path) -> list[Track]:
    path = root / "manifest.json"
    return json.loads(path.read_text())["tracks"] if path.exists() else []


def save_manifest(root: Path, tracks: list[Track]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "manifest.json").write_text(
        json.dumps({"tracks": tracks}, indent=1, ensure_ascii=False)
    )


def remove(root: Path, sources: list[str]) -> None:
    """Delete downloaded files for the given sources; the whole corpus if none remain."""
    for source in sources:
        shutil.rmtree(root / source, ignore_errors=True)
    remaining = [t for t in load_manifest(root) if t["source"] not in sources]
    if remaining:
        save_manifest(root, remaining)
    else:
        shutil.rmtree(root, ignore_errors=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("command", choices=("fetch", "remove", "status"))
    parser.add_argument("sources", nargs="*", help=f"default: all ({', '.join(SOURCES)})")
    args = parser.parse_args(argv)
    if unknown := set(args.sources) - set(SOURCES):
        parser.error(f"unknown source(s): {', '.join(sorted(unknown))}")
    sources = args.sources or list(SOURCES)

    if args.command == "fetch":
        fetchers = {"jamendolyrics": fetch_jamendo, "guitarset": fetch_guitarset}
        for source in sources:
            fetched = fetchers[source](ROOT)
            kept = [t for t in load_manifest(ROOT) if t["source"] != source]
            save_manifest(ROOT, kept + fetched)
    elif args.command == "remove":
        remove(ROOT, sources)
    tracks = load_manifest(ROOT)
    for source in SOURCES:
        print(f"{source}: {sum(t['source'] == source for t in tracks)} tracks")
    if not tracks:
        print(f"corpus empty ({ROOT} absent)", file=sys.stderr)


if __name__ == "__main__":
    main()
