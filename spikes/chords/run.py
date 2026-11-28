"""P0-6 spike: compare chord recognizers on GuitarSet comp excerpts.

Throwaway code. Run from spikes/chords:
    TF_USE_LEGACY_KERAS=1 uv run python run.py [method ...]
Results are cached per method in results/<method>.json; report.py summarizes.
"""

import json
import os
import sys
import time
import warnings
from collections.abc import Callable
from pathlib import Path

import librosa
import mir_eval
import numpy as np

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
CORPUS = HERE.parents[1] / "testdata"
OUT = HERE / "results"
Seg = list[tuple[float, float, str]]

NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def baseline(path: str) -> Seg:
    """librosa CQT chroma + 24 triad templates + Viterbi smoothing (no learned model)."""
    y, sr = librosa.load(path, sr=22050, mono=True)
    hop = 2048
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    labels, templates = [], []
    for root in range(12):
        for quality, third in (("maj", 4), ("min", 3)):
            t = np.zeros(12)
            t[[root, (root + third) % 12, (root + 7) % 12]] = 1
            labels.append(f"{NOTES[root]}:{quality}")
            templates.append(t / np.linalg.norm(t))
    labels.append("N")
    templates.append(np.ones(12) / np.sqrt(12) * 0.6)  # weak match wins only on flat/quiet frames
    sim = np.array(templates) @ (chroma / (np.linalg.norm(chroma, axis=0) + 1e-9))
    probs = np.exp(sim * 10)
    probs /= probs.sum(axis=0)
    states = librosa.sequence.viterbi_discriminative(
        probs, librosa.sequence.transition_loop(len(labels), 0.95)
    )
    times = librosa.frames_to_time(np.arange(len(states) + 1), sr=sr, hop_length=hop)
    return merge([(times[i], times[i + 1], labels[s]) for i, s in enumerate(states)])


def chordino(path: str) -> Seg:
    import vamp

    y, sr = librosa.load(path, sr=44100, mono=True)
    out = vamp.collect(y, sr, "nnls-chroma:chordino")["list"]
    starts = [float(e["timestamp"]) for e in out] + [len(y) / sr]
    return [(starts[i], starts[i + 1], chordino_to_harte(e["label"])) for i, e in enumerate(out)]


def chordino_to_harte(label: str) -> str:
    """Chordino emits 'Ebmaj7', 'F#m', 'N'; keep root + major/minor triad for majmin scoring."""
    if label == "N":
        return "N"
    label = label.split("/")[0]
    root = label[:2] if len(label) > 1 and label[1] in "#b" else label[:1]
    rest = label[len(root) :]
    minor = rest.startswith("m") and not rest.startswith("maj")
    return f"{root}:{'min' if minor else 'maj'}"


def autochord(path: str) -> Seg:
    import autochord as ac

    return [(float(s), float(e), lab) for s, e, lab in ac.recognize(path)]


def madmom(path: str) -> Seg:
    from madmom.features.chords import CNNChordFeatureProcessor, CRFChordRecognitionProcessor

    feats = CNNChordFeatureProcessor()(path)
    return [(float(s), float(e), str(lab)) for s, e, lab in CRFChordRecognitionProcessor()(feats)]


_btc: dict[str, object] = {}


def btc(path: str) -> Seg:
    import torch

    if not _btc:
        import yaml

        # BTC (2020) uses np.float, removed in NumPy 1.24; NumPy documents it as plain float.
        np.float = float  # type: ignore[attr-defined]
        sys.path.insert(0, str(HERE / "btc"))
        from btc_model import BTC_model, HParams  # type: ignore[import-not-found]
        from utils.mir_eval_modules import idx2chord  # type: ignore[import-not-found]

        # Read the config ourselves: BTC's HParams.load uses yaml.load without a safe Loader.
        config = HParams(**yaml.safe_load((HERE / "btc" / "run_config.yaml").read_text()))
        # weights_only: tensors + allowlisted numpy types only; never runs pickled code.
        # mean/std are numpy float64 scalars, so allow exactly those numpy types and nothing else.
        from numpy._core import multiarray

        allowed = [(multiarray.scalar, "numpy.core.multiarray.scalar"), np.dtype, np.dtypes.Float64DType]
        with torch.serialization.safe_globals(allowed):
            ckpt = torch.load(HERE / "btc" / "test" / "btc_model.pt", map_location="cpu", weights_only=True)
        model = BTC_model(config=config.model)
        model.load_state_dict(ckpt["model"])
        model.eval()
        _btc.update(model=model, config=config, mean=ckpt["mean"], std=ckpt["std"], idx=idx2chord)
    from utils.mir_eval_modules import audio_file_to_features  # type: ignore[import-not-found]

    config, model = _btc["config"], _btc["model"]
    feature, per_sec, _ = audio_file_to_features(path, config)
    feature = (feature.T - _btc["mean"]) / _btc["std"]
    n = config.model["timestep"]  # type: ignore[attr-defined]
    pad = n - feature.shape[0] % n
    feature = np.pad(feature, ((0, pad), (0, 0)))
    x = torch.tensor(feature, dtype=torch.float32).unsqueeze(0)
    preds = []
    with torch.no_grad():
        for t in range(feature.shape[0] // n):
            attn, _ = model.self_attn_layers(x[:, n * t : n * (t + 1)])  # type: ignore[attr-defined]
            p, _ = model.output_layer(attn)  # type: ignore[attr-defined]
            preds.extend(p.squeeze().tolist())
    preds = preds[: len(preds) - pad]
    idx = _btc["idx"]
    return merge([(i * per_sec, (i + 1) * per_sec, idx[p]) for i, p in enumerate(preds)])  # type: ignore[index]


def merge(segs: Seg) -> Seg:
    out: Seg = []
    for s, e, lab in segs:
        if out and out[-1][2] == lab:
            out[-1] = (out[-1][0], e, lab)
        else:
            out.append((s, e, lab))
    return out


METHODS: dict[str, Callable[[str], Seg]] = {
    "baseline": baseline,
    "chordino": chordino,
    "autochord": autochord,
    "madmom": madmom,
    "btc": btc,
}


def references(jams_path: Path) -> dict[str, Seg]:
    refs = {}
    for a in json.loads(jams_path.read_text())["annotations"]:
        if a["namespace"] == "chord":
            kind = "performed" if "Semi-automatic" in a["annotation_metadata"]["data_source"] else "instructed"
            refs[kind] = [(d["time"], d["time"] + d["duration"], d["value"]) for d in a["data"]]
    return refs


def score(ref: Seg, est: Seg) -> dict[str, float]:
    r_int = np.array([[s, e] for s, e, _ in ref])
    e_int = np.array([[s, e] for s, e, _ in est])
    m = mir_eval.chord.evaluate(r_int, [lab for *_, lab in ref], e_int, [lab for *_, lab in est])
    return {k: float(m[k]) for k in ("root", "majmin", "seg")}


def main() -> None:
    tracks = [t for t in json.loads((CORPUS / "manifest.json").read_text())["tracks"] if t["source"] == "guitarset"]
    OUT.mkdir(exist_ok=True)
    for name in sys.argv[1:] or METHODS:
        rows, cpu, wall, audio_s = [], 0.0, 0.0, 0.0
        for i, t in enumerate(tracks, 1):
            path = str(CORPUS / t["audio"])
            start, start_wall = time.process_time(), time.perf_counter()
            est = METHODS[name](path)
            cpu += time.process_time() - start
            wall += time.perf_counter() - start_wall
            audio_s += librosa.get_duration(path=path)
            refs = references(CORPUS / t["chords"])
            rows.append({"id": t["id"], **{f"{k}_{m}": v for k, r in refs.items() for m, v in score(r, est).items()}})
            print(f"{name} {i}/{len(tracks)}", end="\r", flush=True)
        (OUT / f"{name}.json").write_text(
            json.dumps({"cpu_s": cpu, "wall_s": wall, "audio_s": audio_s, "tracks": rows}, indent=1)
        )
        print(f"{name}: done, {cpu:.0f} CPU s / {wall:.0f} wall s for {audio_s / 60:.0f} audio min")


if __name__ == "__main__":
    main()
