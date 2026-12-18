#!/usr/bin/env python3
"""Build the 1-5 min demo video from REAL execution evidence.

Scenes are rendered from captured terminal/log/report text files in
demo/evidence/ (produced by actual runs). Narration via local Piper TTS,
subtitles burned in. Nothing here fabricates a run: if an evidence file
is missing, the build fails loudly.
"""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "demo" / "evidence"
OUT = ROOT / "demo"
W, H = 1920, 1080
BG, FG, ACCENT, MUTED = (13, 17, 23), (230, 237, 243), (63, 185, 80), (139, 148, 158)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def slide(title: str, body: str, path: Path, mono: bool = True) -> None:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 110], fill=(22, 27, 34))
    d.text((60, 30), title, font=font(BOLD, 44), fill=ACCENT)
    y = 150
    f = font(MONO if mono else FONT, 30 if mono else 36)
    for raw in body.splitlines():
        for line in textwrap.wrap(raw, 92 if mono else 74) or [""]:
            if y > H - 170:
                break
            d.text((60, y), line, font=f, fill=FG)
            y += 40 if mono else 48
    d.text((60, H - 70), "Opportunity Intelligence Agent — Powered by OpenMinion 0.1.27 · Cortensor Hackathon #5",
           font=font(FONT, 26), fill=MUTED)
    img.save(path)


def evidence(name: str, max_lines: int = 20) -> str:
    p = EV / name
    if not p.exists():
        sys.exit(f"MISSING EVIDENCE {p} — run the agent first; refusing to fabricate")
    lines = [ln.rstrip() for ln in p.read_text(errors="replace").splitlines() if ln.strip()]
    return "\n".join(lines[:max_lines])


def main() -> None:
    scenes = [
        ("Opportunity Intelligence Agent",
         "A working AI agent on the OpenMinion 0.1 Python SDK (0.1.27)\n"
         "for Cortensor Hackathon #5.\n\n"
         "It researches a Web3 opportunity from a URL or description and\n"
         "separates verified facts, unverified claims, risk flags and its\n"
         "own assessment. Telegram output is a draft — never auto-posted.\n\n"
         "Model: local Ollama (no API key). Everything you will see is\n"
         "captured from real runs on this machine.",
         "This is the Opportunity Intelligence Agent, built on the OpenMinion "
         "zero point one Python SDK for Cortensor Hackathon number five. It "
         "researches a Web3 opportunity and separates verified facts from "
         "unverified claims and risk flags. Everything in this demo is captured "
         "from real runs, using a local Ollama model with no API key.", False),
        ("1 · Diagnostics — SDK + provider", evidence("diagnostics.txt"),
         "First, diagnostics. The SDK is version zero point one point two seven, "
         "and OpenMinion's doctor runs a real model turn against the local "
         "Ollama provider before we start.", True),
        ("2 · Real model-backed run", evidence("run_sample.txt"),
         "Now a real model-backed run. OpenMinion executes the agent, forces the "
         "read-only research tool first, and the model returns a typed, "
         "schema-validated analysis.", True),
        ("3 · Structured report", evidence("report_excerpt.txt"),
         "The report separates verified facts, unverified claims, missing "
         "information and risk flags, with an explicit confidence level. A "
         "professional-looking website is never treated as proof of legitimacy.", True),
        ("4 · Human approval gate", evidence("approval.txt"),
         "Saving is a write tool gated by OpenMinion's approval callback. The "
         "human sees the tool and argument preview. Deny it, and nothing is "
         "written. The Telegram announcement is only ever a draft.", True),
        ("5 · Scam-pattern example", evidence("run_scam.txt"),
         "On a scam-style example, the agent flags guaranteed returns, "
         "send-crypto-get-more, pay-to-claim fees and seed-phrase requests, "
         "instead of amplifying the opportunity.", True),
        ("6 · Tests actually run", evidence("tests.txt"),
         "The test suite covers extraction, scam patterns, SSRF refusal, "
         "invalid URLs, SDK import, and a live model run. Exact counts are in "
         "the test report.", True),
        ("Building blocks tested",
         "Exercised: agent execution · models (Ollama provider) · tools\n"
         "(forced, READ_ONLY scope) · permissions / approval_callback ·\n"
         "sessions · typed output validation · timeouts & provider errors ·\n"
         "diagnostics (doctor).\n\n"
         "Not used, honestly: memory, skills, tasks, delegation — this\n"
         "workflow does not need them. Details, rough edges and the\n"
         "undocumented approval callback: BUILDING_BLOCKS_TESTED.md",
         "We exercised agent execution, models, forced read-only tools, "
         "permissions and approval, sessions, typed output, timeouts, errors "
         "and diagnostics. Memory, skills, tasks and delegation were not used, "
         "and we say so honestly in the building blocks report. Thanks for watching.", False),
    ]
    work = OUT / "build"
    work.mkdir(parents=True, exist_ok=True)
    clips = []
    for i, (title, body, narration, mono) in enumerate(scenes):
        img = work / f"scene{i}.png"
        slide(title, body, img, mono)
        audio = work / f"scene{i}.wav"
        subs = work / f"scene{i}.srt"
        voice = ROOT / "demo" / "voices" / "en_US-lessac-medium.onnx"
        subprocess.run([sys.executable, "-m", "piper", "-m", str(voice),
                        "-f", str(audio)], input=narration.encode(), check=True)
        # sentence-timed subtitles proportional to length
        import re as _re
        dur0 = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(audio)]))
        sents = [x.strip() for x in _re.split(r"(?<=[.!?]) ", narration) if x.strip()]
        total = sum(len(x) for x in sents) or 1
        t, blocks = 0.0, []
        for j, sent in enumerate(sents, 1):
            span = dur0 * len(sent) / total
            def ts(v):
                return f"{int(v//3600):02d}:{int(v%3600//60):02d}:{v%60:06.3f}".replace(".", ",")
            blocks.append(f"{j}\n{ts(t)} --> {ts(t+span)}\n{sent}\n")
            t += span
        subs.write_text("\n".join(blocks))
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(audio)]))
        clip = work / f"clip{i}.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(img),
                        "-i", str(audio), "-t", str(dur + 0.6),
                        "-vf", f"subtitles={subs}:force_style='FontSize=13,PrimaryColour=&Hffffff,OutlineColour=&H000000,BorderStyle=1,Outline=2,MarginV=28'",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
                        "-c:a", "aac", "-shortest", str(clip)], check=True)
        clips.append(clip)
        print(f"scene {i}: {title} ({dur:.1f}s narration)")
    listing = work / "concat.txt"
    listing.write_text("".join(f"file '{c}'\n" for c in clips))
    final = OUT / "opportunity-intelligence-agent-demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", str(final)], check=True)
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(final)]))
    print(json.dumps({"video": str(final), "duration_seconds": round(dur, 1),
                      "size_bytes": final.stat().st_size}))


if __name__ == "__main__":
    main()
