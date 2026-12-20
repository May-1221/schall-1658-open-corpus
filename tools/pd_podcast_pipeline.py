#!/usr/bin/env python3
"""pd_podcast_pipeline.py — turn any public-domain text into structured bilingual
segments and multilingual podcast script templates.

This is a reusable, dependency-free scaffold for the open workflow:
public-domain source -> cleaned paragraphs -> aligned segments -> podcast
script templates in one or more target languages.

It does NOT call any translation or text-to-speech service. Translations are
read from an optional parallel file (one paragraph per block, same order as the
source) or left as clearly marked TODO slots for a human or AI translator.
The output is plain text/JSON/Markdown that can be fed to any TTS engine.

Examples:
    python3 tools/pd_podcast_pipeline.py --help
    python3 tools/pd_podcast_pipeline.py --input corpus/episodes/ep02/latin.txt \
        --source-lang la --lang zh-Hant --lang de --output build/ep02
    python3 tools/pd_podcast_pipeline.py --input source.txt --translation zh-Hant=source.zh.txt \
        --lang zh-Hant --output build/demo
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LANG_NAMES = {
    "la": "Latin", "sv": "Swedish", "de": "German", "en": "English",
    "zh-Hant": "Traditional Chinese", "zh-Hans": "Simplified Chinese",
    "fr": "French", "es": "Spanish", "ja": "Japanese", "ko": "Korean",
}
HEADER_LINE = re.compile(r"^\s*#")
PAGE_MARK = re.compile(r"^\s*\[(?:BSB|LB|PDF|p\.?|page)\s*[^\]]*\]\s*$", re.I)


def clean_text(raw: str) -> str:
    """Drop comment headers, standalone page markers and stray whitespace."""
    lines = []
    for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if HEADER_LINE.match(line) or PAGE_MARK.match(line):
            continue
        lines.append(line.rstrip())
    return "\n".join(lines).strip()


def paragraphs(text: str) -> list[str]:
    blocks = re.split(r"\n\s*\n", text)
    out = []
    for b in blocks:
        joined = re.sub(r"\s*\n\s*", " ", b).strip()
        if joined:
            out.append(joined)
    return out


def split_long(paras: list[str], max_chars: int) -> list[str]:
    """Split very long paragraphs at sentence boundaries so each segment stays
    short enough for a podcast beat or an LLM translation chunk."""
    if max_chars <= 0:
        return paras
    result = []
    for p in paras:
        if len(p) <= max_chars:
            result.append(p)
            continue
        sentences = re.split(r"(?<=[.!?;。！？；])\s+", p)
        buf = ""
        for s in sentences:
            if buf and len(buf) + 1 + len(s) > max_chars:
                result.append(buf)
                buf = s
            else:
                buf = f"{buf} {s}".strip()
        if buf:
            result.append(buf)
    return result


def parse_translation_args(items: list[str]) -> dict[str, Path]:
    mapping = {}
    for item in items or []:
        if "=" not in item:
            raise SystemExit(f"--translation expects LANG=FILE, got: {item}")
        lang, path = item.split("=", 1)
        mapping[lang.strip()] = Path(path.strip())
    return mapping


def load_translation(path: Path) -> list[str]:
    return paragraphs(clean_text(path.read_text(encoding="utf-8")))


def script_template(segments: list[dict], lang: str, source_lang: str, title: str,
                    show_name: str, episode: str) -> str:
    lang_name = LANG_NAMES.get(lang, lang)
    src_name = LANG_NAMES.get(source_lang, source_lang)
    lines = [
        f"# Podcast script template — {title}",
        "",
        f"- Target language: {lang_name} ({lang})",
        f"- Source language: {src_name} ({source_lang})",
        f"- Episode: {episode or 'TBD'}",
        "",
        "## Opening (fill in)",
        "",
        f"[INTRO in {lang_name}: welcome listeners to {show_name}; name the work, "
        "its writing/publication date, and the years the content covers.]",
        "",
        "## Reading",
        "",
    ]
    for seg in segments:
        text = seg["translations"].get(lang)
        lines.append(f"### Segment {seg['index']:03d}")
        lines.append("")
        lines.append(f"> {src_name}: {seg['source']}")
        lines.append("")
        if text:
            lines.append(text)
        else:
            lines.append(f"[TODO {lang_name} translation of segment {seg['index']:03d}]")
        lines.append("")
    lines += [
        "## Closing (fill in)",
        "",
        f"[OUTRO in {lang_name}: short recap, note on sources, preview of the next episode.]",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Turn a public-domain text into structured bilingual segments and "
                    "multilingual podcast script templates.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    ap.add_argument("--input", "-i", required=True, type=Path, help="public-domain source text (UTF-8)")
    ap.add_argument("--source-lang", default="la", help="language code of the source text")
    ap.add_argument("--lang", "-l", action="append", default=[],
                    help="target language code for script templates (repeatable)")
    ap.add_argument("--translation", "-t", action="append", default=[], metavar="LANG=FILE",
                    help="existing translation, paragraphs aligned by order (repeatable)")
    ap.add_argument("--output", "-o", type=Path, default=Path("build"), help="output directory")
    ap.add_argument("--max-chars", type=int, default=1200,
                    help="split source paragraphs longer than this (0 = never split)")
    ap.add_argument("--title", default=None, help="work title used in templates")
    ap.add_argument("--show-name", default="[Show name]", help="podcast show name used in templates")
    ap.add_argument("--episode", default="", help="episode label used in templates")
    args = ap.parse_args(argv)

    if not args.input.is_file():
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 2
    targets = args.lang or ["zh-Hant"]
    translations = parse_translation_args(args.translation)
    for lang, p in translations.items():
        if not p.is_file():
            print(f"error: translation file not found: {p}", file=sys.stderr)
            return 2
        if lang not in targets:
            targets.append(lang)

    raw = args.input.read_text(encoding="utf-8")
    paras = split_long(paragraphs(clean_text(raw)), args.max_chars)
    if not paras:
        print("error: no text found after cleaning", file=sys.stderr)
        return 1

    loaded = {lang: load_translation(p) for lang, p in translations.items()}
    segments = []
    for i, src in enumerate(paras, start=1):
        seg = {"index": i, "source": src, "source_chars": len(src), "translations": {}}
        for lang, plist in loaded.items():
            seg["translations"][lang] = plist[i - 1] if i - 1 < len(plist) else None
        segments.append(seg)

    warnings = []
    for lang, plist in loaded.items():
        if len(plist) != len(paras):
            warnings.append(f"{lang}: {len(plist)} translated paragraphs vs {len(paras)} source "
                            "segments; alignment by order is approximate, please review.")

    args.output.mkdir(parents=True, exist_ok=True)
    stem = args.input.stem
    if stem.lower() in {"latin", "source", "text", "input", "original"} and args.input.parent.name:
        stem = f"{args.input.parent.name}-{stem}"  # e.g. ep02-latin, so outputs of different episodes do not collide
    title = args.title or stem
    seg_path = args.output / f"{stem}.segments.json"
    payload = {
        "input": args.input.name,
        "title": title,
        "source_lang": args.source_lang,
        "target_langs": targets,
        "segment_count": len(segments),
        "alignment_warnings": warnings,
        "segments": segments,
    }
    seg_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written = [seg_path]
    for lang in targets:
        p = args.output / f"{stem}.script.{lang}.md"
        p.write_text(script_template(segments, lang, args.source_lang, title,
                                     args.show_name, args.episode), encoding="utf-8")
        written.append(p)

    print(f"{len(segments)} segments from {args.input}")
    for w in warnings:
        print("warning: " + w)
    for p in written:
        print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
