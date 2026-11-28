from pathlib import Path

from tools.corpus import load_manifest, normalize_license, parse_jamendo, remove, save_manifest

CSV = (
    "URL,Filepath,Artist,Title,Genre,LicenseType,Language,LyricOverlap,Polyphonic,NonLexical\n"
    "https://x/1,A_-_B.mp3,A,B,Pop,CC  BY-NC-SA,English,false,false,false\n"
)


def test_normalize_license() -> None:
    assert normalize_license("BY-ND") == "CC BY-ND"
    assert normalize_license("CC  BY-NC-SA") == "CC BY-NC-SA"
    assert normalize_license("CC BY") == "CC BY"


def test_parse_jamendo() -> None:
    [t] = parse_jamendo(CSV)
    assert t["license"] == "CC BY-NC-SA"
    assert t["audio"] == "jamendolyrics/mp3/A_-_B.mp3"
    assert t["lines"] == "jamendolyrics/annotations/lines/A_-_B.csv"


def test_remove_one_source_keeps_other(tmp_path: Path) -> None:
    for source in ("jamendolyrics", "guitarset"):
        (tmp_path / source).mkdir()
        (tmp_path / source / "f").write_text("x")
    save_manifest(tmp_path, [{"source": "jamendolyrics"}, {"source": "guitarset"}])

    remove(tmp_path, ["guitarset"])
    assert not (tmp_path / "guitarset").exists()
    assert (tmp_path / "jamendolyrics" / "f").exists()
    assert load_manifest(tmp_path) == [{"source": "jamendolyrics"}]

    remove(tmp_path, ["jamendolyrics"])
    assert not tmp_path.exists()
