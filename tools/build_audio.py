#!/usr/bin/env python3
"""Generate and inline the French neural-voice clips used by the game.

Requires:
    pip install edge-tts

Usage:
    python3 tools/build_audio.py

The script extracts every French phrase that the UI can read aloud from
index.html, synthesizes both a female and a male fr-FR neural voice, and
replaces the <script id="audioClips"> JSON block in place.
"""

import argparse
import asyncio
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parents[1]
HTML_PATH = ROOT / "index.html"
VOICES = {
    "female": "fr-FR-YvetteNeural",
    "male": "fr-FR-YvesNeural",
}
RATE = "-6%"

NODE_EXTRACTOR = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const match = html.match(/const LEVELS = (\[[\s\S]*?\n      \]);\n\n      const SCENE_ART/);
if (!match) throw new Error("Could not locate LEVELS in index.html");
const LEVELS = Function("return " + match[1])();
const texts = new Set(["Bonjour"]);
const add = (value) => {
  if (typeof value === "string" && value.trim()) texts.add(value.trim());
};
for (const level of LEVELS) {
  if (level.lesson) {
    for (const step of level.lesson.steps) {
      for (const word of step.words || []) add(word.word);
      for (const phrase of step.phrases || []) add(phrase.fr);
      for (const example of step.examples || []) add(example.fr);
      if (step.check) add(step.check.correct);
    }
  }
  for (const word of level.vocab || []) add(word.word);
  for (const word of level.extraVocab || []) add(word.word);
  for (const question of level.questions || []) {
    if (question.contextFr) add(question.contextFr);
    add(question.correct);
  }
}
console.log(JSON.stringify(Array.from(texts)));
"""


def extract_texts() -> list:
    result = subprocess.run(
        ["node", "-e", NODE_EXTRACTOR, str(HTML_PATH)],
        check=True,
        capture_output=True,
        text=True,
    )
    texts = json.loads(result.stdout)
    # Every read-aloud target should be French (or a short French form), never Chinese.
    cleaned = []
    for text in texts:
        if not re.search(r"[A-Za-zÀ-ÿ]", text):
            continue
        if re.search(r"[\u4e00-\u9fff]", text):
            raise RuntimeError("Non-French text found in audio manifest: %r" % text)
        cleaned.append(text)
    return cleaned


def cache_path(cache_root: Path, voice_key: str, text: str) -> Path:
    voice_name = VOICES[voice_key]
    digest = hashlib.sha1((voice_name + "\n" + RATE + "\n" + text).encode("utf-8")).hexdigest()[:20]
    return cache_root / voice_key / (digest + ".mp3")


async def synthesize_one(text: str, voice_key: str, voice_name: str, cache_root: Path, sem: asyncio.Semaphore) -> None:
    target = cache_path(cache_root, voice_key, text)
    if target.exists() and target.stat().st_size > 1500:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    async with sem:
        last_error = None
        for attempt in range(5):
            temp = target.with_suffix(".part.mp3")
            try:
                if temp.exists():
                    temp.unlink()
                communicate = edge_tts.Communicate(text, voice_name, rate=RATE)
                await communicate.save(str(temp))
                if not temp.exists() or temp.stat().st_size < 1500:
                    raise RuntimeError("audio payload too small")
                os.replace(temp, target)
                return
            except Exception as error:  # Retry transient network/service errors.
                last_error = error
                if temp.exists():
                    temp.unlink()
                await asyncio.sleep(0.8 + attempt * 1.4)
        raise RuntimeError("TTS failed for %r (%s): %s" % (text, voice_name, last_error))


async def synthesize_all(texts: list, cache_root: Path, concurrency: int) -> None:
    sem = asyncio.Semaphore(concurrency)
    tasks = []
    for text in texts:
        for voice_key, voice_name in VOICES.items():
            tasks.append(synthesize_one(text, voice_key, voice_name, cache_root, sem))
    await asyncio.gather(*tasks)


def inline_clips(html: str, texts: list, cache_root: Path) -> tuple:
    clips = {}
    raw_bytes = 0
    for text in texts:
        entry = {}
        for voice_key in VOICES:
            path = cache_path(cache_root, voice_key, text)
            payload = path.read_bytes()
            raw_bytes += len(payload)
            entry[voice_key] = base64.b64encode(payload).decode("ascii")
        clips[text] = entry
    serialized = json.dumps(clips, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pattern = re.compile(r'<script id="audioClips" type="application/json">[\s\S]*?</script>')
    replacement = '<script id="audioClips" type="application/json">' + serialized + "</script>"
    updated, count = pattern.subn(lambda _match: replacement, html, count=1)
    if count != 1:
        raise RuntimeError('Could not find the <script id="audioClips"> block')
    return updated, len(serialized), raw_bytes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", default="/tmp/petit-francais-audio-cache", help="MP3 cache directory")
    parser.add_argument("--concurrency", type=int, default=8, help="Concurrent TTS requests")
    parser.add_argument("--list", action="store_true", help="Only print the extracted phrase list")
    args = parser.parse_args()

    texts = extract_texts()
    if args.list:
        print(json.dumps(texts, ensure_ascii=False, indent=2))
        print("Total:", len(texts), file=sys.stderr)
        return

    cache_root = Path(args.cache)
    cache_root.mkdir(parents=True, exist_ok=True)
    print("Synthesizing %d phrases × %d voices..." % (len(texts), len(VOICES)))
    asyncio.run(synthesize_all(texts, cache_root, max(1, args.concurrency)))

    html = HTML_PATH.read_text(encoding="utf-8")
    updated, json_chars, raw_bytes = inline_clips(html, texts, cache_root)
    temp = HTML_PATH.with_suffix(".html.tmp")
    temp.write_text(updated, encoding="utf-8")
    os.replace(temp, HTML_PATH)
    print("Inlined %d clips · raw audio %.2f MB · JSON %.2f MB · HTML %.2f MB" % (
        len(texts) * len(VOICES),
        raw_bytes / 1024 / 1024,
        json_chars / 1024 / 1024,
        HTML_PATH.stat().st_size / 1024 / 1024,
    ))


if __name__ == "__main__":
    main()
