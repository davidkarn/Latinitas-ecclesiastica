"""Step 3 (optional): remove background hiss from aligned parts and re-cut their verse clips.

Parts 001-007 (Genesis and Exodus 1-22) and 062-068 (Job 33 to the Psalms) carry a flat broadband hiss: in
the pauses, 4-16 kHz sits ~10-15 dB above the rest of the recording. Part 058 (Esther 9-16) instead has a
6-8 kHz noise band for its first 9 1/2 minutes, which the FFT denoiser hardly touches; it gets non-local-means
denoising over that stretch only (PART_FILTERS). This denoises a whole part with ffmpeg's FFT denoiser, then re-cuts each verse
at the cut points align_split.py recorded (source_start/source_end), so word timings stay valid as they are.
Run it after align_split.py; re-aligning a part overwrites the clips with unfiltered ones again.

Usage: .venv/bin/python scripts/denoise_verses.py resources/audio/vulgate/bibliasacra_0{0[1-7],58,6[2-8]}_*128kb.mp3
       ... --filter none   (re-cut from the original audio, undoing the denoise)
"""
import argparse, json, os, pathlib, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "resources" / "audio" / "vulgate" / "verses"
# White-noise model, 18 dB reduction, noise floor -42 dB tracked through the file: brings the hiss down to the
# level of the other parts (-55 dB at 4-16 kHz in pauses) and leaves the voice within ~0.3 dB.
DEFAULT_FILTER = "afftdn=nt=w:nr=18:nf=-42:tn=1"
# Parts that need something else. 058: the band ends by 564.7 s (a silent pause), so split there and filter the
# first piece; -17 dB at 6-8 kHz in pauses, speech unchanged in every band. The total length is kept exactly.
PART_FILTERS = {
    "bibliasacra_058_vulgataclementina_128kb": "asplit[a][b];[a]atrim=0:564.7,asetpts=PTS-STARTPTS,anlmdn=s=0.002[a1];"
                                               "[b]atrim=564.7,asetpts=PTS-STARTPTS[b1];[a1][b1]concat=n=2:v=0:a=1",
}


def process(mp3, af):
    mp3 = pathlib.Path(mp3)
    meta_file = OUT_DIR / f"{mp3.stem}.json"
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(dir=OUT_DIR.parent) as tmp:
        full = pathlib.Path(tmp) / "full.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "44100"]
                       + (["-af", af] if af else []) + ["-y", str(full)], check=True)
        for v in meta["verses"]:
            out = OUT_DIR / v["audio_file"]
            part = out.with_suffix(".tmp.mp3")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{v['source_start']:.3f}", "-to", f"{v['source_end']:.3f}",
                            "-i", str(full), "-c:a", "libmp3lame", "-b:a", "128k",
                            "-metadata", f"title={v['book']} {v['chapter']}:{v['verse']}",
                            "-metadata", "artist=Vulgata Clementina", "-metadata", "album=Biblia Sacra",
                            str(part)], check=True)
            os.replace(part, out)
    if af:
        meta["denoise"] = af
    else:
        meta.pop("denoise", None)
    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{mp3.name}: {len(meta['verses'])} verses re-cut ({af or 'no filter'})", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--filter", help='ffmpeg audio filter for every part given, or "none" for the original audio '
                                     '(default: PART_FILTERS, else DEFAULT_FILTER)')
    a = ap.parse_args()
    for p in a.parts:
        af = a.filter or PART_FILTERS.get(pathlib.Path(p).stem, DEFAULT_FILTER)
        process(p, None if af == "none" else af)


if __name__ == "__main__":
    main()
