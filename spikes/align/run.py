"""P0-7 spike: lyrics forced alignment on JamendoLyrics (known text, no LRC).

Throwaway code. Run from spikes/align:
    uv run python run.py            # 20-song subset (5 per language)
Configs: stable-ts (Whisper small) and WhisperX (wav2vec2 CTC), each on the
full mix and on Demucs-separated vocals. Results cached in results/<config>.json.
"""

import csv
import json
import subprocess
import sys
import time
import warnings
from collections.abc import Callable
from pathlib import Path

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
CORPUS = HERE.parents[1] / "testdata"
CACHE = HERE / "cache"
OUT = HERE / "results"
LANG = {"English": "en", "German": "de", "Spanish": "es", "French": "fr"}
PER_LANGUAGE = 5
Words = list[tuple[str, float | None]]  # (text, start) as returned by the aligner


def subset() -> list[dict[str, str]]:
    tracks = [t for t in json.loads((CORPUS / "manifest.json").read_text())["tracks"] if t["source"] == "jamendolyrics"]
    out = []
    for lang in LANG:
        out += sorted((t for t in tracks if t["language"] == lang), key=lambda t: t["id"])[:PER_LANGUAGE]
    return out


def vocals(track: dict[str, str]) -> tuple[Path, float]:
    """Demucs htdemucs vocals stem, cached. Returns (path, wall seconds spent, 0 if cached)."""
    stem = Path(track["audio"]).stem
    path = CACHE / "htdemucs" / stem / "vocals.wav"
    if path.exists():
        return path, 0.0
    start = time.perf_counter()
    subprocess.run(
        [sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", str(CACHE), str(CORPUS / track["audio"])],
        check=True,
        capture_output=True,
    )
    return path, time.perf_counter() - start


_models: dict[str, object] = {}


def stable_ts(audio: Path, text: str, lang: str) -> Words:
    import stable_whisper

    model = _models.setdefault("whisper", stable_whisper.load_model("small", device="cpu"))
    result = model.align(str(audio), text, language=lang)  # type: ignore[attr-defined]
    return [(w.word, w.start) for w in result.all_words()]


def whisperx_align(audio: Path, text: str, lang: str) -> Words:
    import whisperx

    key = f"wx-{lang}"
    if key not in _models:
        _models[key] = whisperx.load_align_model(language_code=lang, device="cpu")
    model, meta = _models[key]  # type: ignore[misc]
    wav = whisperx.load_audio(str(audio))
    seg = [{"text": text, "start": 0.0, "end": len(wav) / 16000}]
    out = whisperx.align(seg, model, meta, wav, "cpu", return_char_alignments=False)
    return [(w["word"], w.get("start")) for w in out["word_segments"]]


ALIGNERS: dict[str, Callable[[Path, str, str], Words]] = {"stable_ts": stable_ts, "whisperx": whisperx_align}


def starts_at_offsets(words: Words, offsets: list[int]) -> list[float | None]:
    """Start time of the predicted word covering each character offset (whitespace removed).

    Aligners re-tokenize text, so predictions are matched to ground truth by character
    position instead of by word index.
    """
    spans, pos = [], 0
    for text, start in words:
        n = len("".join(text.split()))
        spans.append((pos, pos + n, start))
        pos += n
    out: list[float | None] = []
    i = 0
    for off in offsets:
        while i < len(spans) - 1 and spans[i][1] <= off:
            i += 1
        out.append(spans[i][2] if spans and spans[i][0] <= off < spans[i][1] else None)
    return out


def ground_truth(track: dict[str, str]) -> tuple[str, list[int], list[float], list[int], list[float]]:
    text = (CORPUS / track["lyrics"]).read_text()
    lines = [line for line in text.splitlines() if line.strip()]
    word_off, pos = [], 0
    for tok in text.split():
        word_off.append(pos)
        pos += len(tok)
    line_off, pos = [], 0
    for line in lines:
        line_off.append(pos)
        pos += len("".join(line.split()))
    with (CORPUS / track["words"]).open() as f:
        word_t = [float(r["word_start"]) for r in csv.DictReader(f)]
    with (CORPUS / track["lines"]).open() as f:
        line_t = [float(r["start_time"]) for r in csv.DictReader(f)]
    return "\n".join(lines), word_off, word_t, line_off, line_t


def errors(pred: list[float | None], truth: list[float]) -> dict[str, float]:
    errs = [abs(p - t) for p, t in zip(pred, truth, strict=True) if p is not None]
    n = len(truth)
    errs.sort()
    return {
        "n": n,
        "aligned": len(errs) / n,
        "mean": sum(errs) / len(errs) if errs else float("nan"),
        "median": errs[len(errs) // 2] if errs else float("nan"),
        # Unaligned items count as misses in the within-x rates.
        "within_0.3": sum(e <= 0.3 for e in errs) / n,
        "within_0.5": sum(e <= 0.5 for e in errs) / n,
        "within_1.0": sum(e <= 1.0 for e in errs) / n,
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    tracks = subset()
    demucs_wall, audio_s = 0.0, 0.0
    sources: dict[str, Path] = {}
    for i, t in enumerate(tracks, 1):
        path, spent = vocals(t)
        demucs_wall += spent
        sources[t["id"]] = path
        print(f"demucs {i}/{len(tracks)} ({spent:.0f}s)", flush=True)
    import soundfile

    for t in tracks:
        audio_s += soundfile.info(str(CORPUS / t["audio"])).duration
    (OUT / "demucs.json").write_text(json.dumps({"wall_s": demucs_wall, "audio_s": audio_s}))

    for name, align in ALIGNERS.items():
        for input_name in ("mix", "vocals"):
            config = f"{name}_{input_name}"
            if (OUT / f"{config}.json").exists():
                continue
            rows, wall = [], 0.0
            for i, t in enumerate(tracks, 1):
                text, word_off, word_t, line_off, line_t = ground_truth(t)
                audio = CORPUS / t["audio"] if input_name == "mix" else sources[t["id"]]
                start = time.perf_counter()
                words = align(audio, text, LANG[t["language"]])
                wall += time.perf_counter() - start
                rows.append(
                    {
                        "id": t["id"],
                        "language": t["language"],
                        "words": errors(starts_at_offsets(words, word_off), word_t),
                        "lines": errors(starts_at_offsets(words, line_off), line_t),
                    }
                )
                print(f"{config} {i}/{len(tracks)}", flush=True)
            (OUT / f"{config}.json").write_text(
                json.dumps({"wall_s": wall, "audio_s": audio_s, "tracks": rows}, indent=1)
            )


if __name__ == "__main__":
    main()
