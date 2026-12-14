#!/usr/bin/env python3
"""Speak lines with Kokoro-82M (kokoro-onnx). Runs under the voice's own Python.

voice.py starts this with the private environment made by
`setup_wizard.py narration --install`, because the plugin's other scripts run
with `python3 -I` and the system Python, which don't have kokoro-onnx.

    tts_kokoro.py --model M --voices V --voice af_heart --speed 1 --lang en-us --out DIR
        stdin: a JSON list of lines. Writes DIR/000.wav, 001.wav ... (mono 16-bit)
        stdout: a JSON list of {"file", "seconds"}.
    tts_kokoro.py --model M --voices V --list
        stdout: a JSON list of voice names.
"""
import argparse
import json
import pathlib
import sys
import wave


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--voices", required=True)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--lang", default="en-us")
    ap.add_argument("--out")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    from kokoro_onnx import Kokoro  # only in the voice's own environment
    import numpy as np
    kokoro = Kokoro(args.model, args.voices)
    if args.list:
        print(json.dumps(sorted(kokoro.get_voices())))
        return 0
    lines = json.loads(sys.stdin.read() or "[]")
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for i, line in enumerate(lines):
        samples, rate = kokoro.create(line, voice=args.voice, speed=args.speed, lang=args.lang)
        pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        path = out / f"{i:03d}.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(int(rate))
            w.writeframes(pcm)
        made.append({"file": path.name, "seconds": round(len(samples) / float(rate), 3)})
    print(json.dumps(made))
    return 0


if __name__ == "__main__":
    sys.exit(main())
