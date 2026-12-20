#!/usr/bin/env python3
"""Build a structured JSON corpus from corpus/episodes/.

Scans corpus/episodes/epNN/ (latin.txt, script.zh.txt, notes.zh.md),
attaches the matching Medium article from corpus/medium/ when present,
and writes corpus/schall_corpus.json for AI and digital-humanities use.

Standard library only. Python 3.8+.

Usage:
    python3 tools/build_corpus.py
    python3 tools/build_corpus.py --episodes corpus/episodes --output corpus/schall_corpus.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LATIN_WORD = re.compile(r"[A-Za-zÀ-ÿſ]+(?:[-'’][A-Za-zÀ-ÿſ]+)*")
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
PAGE_MARK = re.compile(r"\[BSB p\.\s*(\d+)\]")
TITLE_RE = re.compile(r"建議標題[：:]\s*\**\s*(.+)")


def read(path: Path) -> str | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def split_header(text: str) -> tuple[list[str], str]:
    """Separate leading '# ...' comment lines used in latin.txt files."""
    header, body = [], []
    in_header = True
    for line in text.splitlines():
        if in_header and (line.startswith("#") or not line.strip()):
            if line.startswith("#"):
                header.append(line.lstrip("#").strip())
            continue
        in_header = False
        body.append(line)
    return header, "\n".join(body).strip()


def latin_counts(body: str) -> dict:
    clean = PAGE_MARK.sub(" ", body)
    return {
        "latin_words": len(LATIN_WORD.findall(clean)),
        "latin_chars": len(clean),
        "bsb_page_markers": sorted({int(p) for p in PAGE_MARK.findall(body)}),
    }


def zh_counts(text: str) -> dict:
    return {
        "chinese_chars": len(CJK.findall(text)),
        "total_chars": len(text),
    }


def suggested_title(notes: str | None) -> str | None:
    if not notes:
        return None
    m = TITLE_RE.search(notes)
    if m:
        return m.group(1).strip().strip("*").strip()
    first = next((l for l in notes.splitlines() if l.startswith("# ")), None)
    return first[2:].strip() if first else None


def medium_title(path: Path) -> str | None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def build(episodes_dir: Path, medium_dir: Path) -> dict:
    episodes = []
    for ep_dir in sorted(p for p in episodes_dir.iterdir() if p.is_dir()):
        ep_id = ep_dir.name
        latin_raw = read(ep_dir / "latin.txt")
        script = read(ep_dir / "script.zh.txt")
        notes = read(ep_dir / "notes.zh.md")
        if latin_raw is None and script is None:
            continue
        header, latin_body = split_header(latin_raw) if latin_raw else ([], "")
        num = re.sub(r"\D", "", ep_id)
        med = medium_dir / f"medium-{num}.md"
        entry = {
            "id": ep_id,
            "episode_number": int(num) if num else None,
            "suggested_title_zh": suggested_title(notes),
            "latin": {
                "file": str((ep_dir / "latin.txt").relative_to(ROOT)) if latin_raw else None,
                "source_header": header,
                "text": latin_body,
                "counts": latin_counts(latin_body),
            },
            "chinese_podcast_script": {
                "file": str((ep_dir / "script.zh.txt").relative_to(ROOT)) if script else None,
                "language": "zh-Hant",
                "text": script or "",
                "counts": zh_counts(script or ""),
            },
            "research_notes": {
                "file": str((ep_dir / "notes.zh.md").relative_to(ROOT)) if notes else None,
                "language": "zh-Hant",
                "text": notes or "",
            },
            "medium_article": {
                "file": str(med.relative_to(ROOT)) if med.is_file() else None,
                "title_zh": medium_title(med) if med.is_file() else None,
                "languages": ["la", "zh-Hant", "de"],
                "note": ("Medium article numbering follows the book's chapters and does not "
                         "always match the podcast episode numbering."),
            },
        }
        episodes.append(entry)

    medium_articles = []
    if medium_dir.is_dir():
        for m in sorted(medium_dir.glob("medium-*.md")):
            text = m.read_text(encoding="utf-8")
            medium_articles.append({
                "file": str(m.relative_to(ROOT)),
                "title_zh": medium_title(m),
                "chinese_chars": len(CJK.findall(text)),
                "total_chars": len(text),
            })

    return {
        "corpus": "schall-1658-open-corpus",
        "title": "Johann Adam Schall von Bell (湯若望), Historica Narratio (Vienna, 1665): "
                 "Latin source with Traditional Chinese translation",
        "author_of_source": "Johann Adam Schall von Bell (1592–1666)",
        "translator_zh": "Chin Mei Yu (余沁梅)",
        "source_edition": {
            "work": "Historica Narratio, de initio et progressu missionis Societatis Jesu "
                    "apud Chinenses, ac praesertim in regia Pequinensi",
            "imprint": "Viennae Austriae: Matthaeus Cosmerovius, 1665",
            "digitized_copy": "Bayerische Staatsbibliothek bsb10569877",
            "viewer": "https://www.digitale-sammlungen.de/en/view/bsb10569877",
            "manuscript_note": "A copy of Schall's own account in the Biblioteca da Ajuda "
                               "(Lisbon) is dated 1658; hence the repository name 'schall-1658'.",
        },
        "license": {
            "latin_source": "Public domain (published 1665)",
            "translations_and_notes": "CC BY 4.0",
            "tools": "MIT",
        },
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "episode_count": len(episodes),
        "totals": {
            "latin_words": sum(e["latin"]["counts"]["latin_words"] for e in episodes),
            "chinese_script_chars": sum(
                e["chinese_podcast_script"]["counts"]["chinese_chars"] for e in episodes),
        },
        "episodes": episodes,
        "medium_articles": medium_articles,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--episodes", type=Path, default=ROOT / "corpus" / "episodes",
                    help="directory containing epNN sub-directories")
    ap.add_argument("--medium", type=Path, default=ROOT / "corpus" / "medium",
                    help="directory containing medium-NN.md articles")
    ap.add_argument("--output", "-o", type=Path, default=ROOT / "corpus" / "schall_corpus.json",
                    help="output JSON path")
    args = ap.parse_args(argv)

    if not args.episodes.is_dir():
        print(f"error: episodes directory not found: {args.episodes}", file=sys.stderr)
        return 2
    data = build(args.episodes.resolve(), args.medium.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.output} ({data['episode_count']} episodes, "
          f"{data['totals']['latin_words']} Latin words, "
          f"{data['totals']['chinese_script_chars']} Chinese script characters, "
          f"{len(data['medium_articles'])} Medium articles)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
