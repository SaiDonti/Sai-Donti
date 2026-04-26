#!/usr/bin/env python3
"""Run Claude analysis on pulled Fathom transcripts.

Usage:
    python analyze.py --mode all
    python analyze.py --mode objections --input rec_abc,rec_def
    python analyze.py --mode frameworks --model claude-sonnet-4-5 --output-name brian_only
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import anthropic

from prompts import ANALYSIS_PROMPTS, MERGE_PROMPT, SAI_VOICE_RULES

ROOT = Path(__file__).resolve().parent
TRANSCRIPTS_DIR = ROOT / "transcripts"
ANALYSES_DIR = ROOT / "analyses"
INDEX_PATH = ROOT / "index.json"

# Token-aware batching: ~4 chars per token; 150K-token cap => ~600K chars.
CHAR_BUDGET = 600_000
MAX_OUTPUT_TOKENS = 8000

DEFAULT_MODEL = "claude-opus-4-5"
ALT_MODEL = "claude-sonnet-4-5"


def log(msg: str) -> None:
    print(msg, flush=True)


def load_index() -> dict[str, Any]:
    if not INDEX_PATH.exists():
        return {"recordings": []}
    try:
        with INDEX_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and "recordings" in data:
            return data
    except json.JSONDecodeError:
        pass
    return {"recordings": []}


def select_transcript_files(input_arg: str | None) -> list[Path]:
    index = load_index()
    indexed = {str(r.get("id")): r for r in index.get("recordings", []) if r.get("id")}

    if input_arg:
        wanted_ids = [x.strip() for x in input_arg.split(",") if x.strip()]
        files: list[Path] = []
        for rec_id in wanted_ids:
            f = TRANSCRIPTS_DIR / f"{rec_id}.json"
            if f.exists():
                files.append(f)
            else:
                log(f"[warn] no transcript file for id {rec_id} (looked at {f.name})")
        return files

    if indexed:
        files = []
        for rec_id in indexed:
            f = TRANSCRIPTS_DIR / f"{rec_id}.json"
            if f.exists():
                files.append(f)
        return files

    # Fallback: any JSON in transcripts/.
    return sorted(TRANSCRIPTS_DIR.glob("*.json"))


def format_transcript(record: dict[str, Any]) -> str:
    title = record.get("title") or "Untitled"
    date = record.get("date") or "unknown date"
    attendees = record.get("attendees") or []
    attendees_line = ", ".join(attendees) if attendees else "unknown"
    lines = [f"=== RECORDING: {title} ({date}) ===", f"Speakers: {attendees_line}", ""]
    for seg in record.get("transcript") or []:
        speaker = seg.get("speaker") or "Unknown"
        text = (seg.get("text") or "").strip()
        ts = seg.get("timestamp") or ""
        if not text:
            continue
        lines.append(f"[{speaker}] [{ts}]: {text}")
    lines.append("")
    lines.append("=== END RECORDING ===")
    lines.append("")
    return "\n".join(lines)


def load_formatted(files: list[Path]) -> list[tuple[str, str]]:
    """Return list of (label, formatted_text) for each transcript file."""
    out: list[tuple[str, str]] = []
    for f in files:
        try:
            with f.open("r", encoding="utf-8") as fh:
                record = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            log(f"[warn] could not load {f.name}: {exc}")
            continue
        label = record.get("title") or f.stem
        out.append((label, format_transcript(record)))
    return out


def batch_by_chars(items: list[tuple[str, str]], budget: int) -> list[list[tuple[str, str]]]:
    batches: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    current_size = 0
    for label, text in items:
        size = len(text)
        if size > budget and not current:
            # Single oversized transcript: take it alone; downstream will still send it.
            batches.append([(label, text)])
            continue
        if current and current_size + size > budget:
            batches.append(current)
            current = []
            current_size = 0
        current.append((label, text))
        current_size += size
    if current:
        batches.append(current)
    return batches


def call_claude(client: anthropic.Anthropic, model: str, system: str, user: str) -> str:
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            resp = client.messages.create(
                model=model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            parts = []
            for block in resp.content:
                text = getattr(block, "text", None)
                if text:
                    parts.append(text)
            return "".join(parts).strip()
        except anthropic.RateLimitError as exc:
            last_exc = exc
            wait = 2 ** (attempt + 1)
            log(f"[warn] rate-limited by Anthropic; sleeping {wait}s")
            time.sleep(wait)
        except anthropic.APIError as exc:
            last_exc = exc
            wait = 2 ** (attempt + 1)
            log(f"[warn] Anthropic API error ({type(exc).__name__}); retry in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Claude call failed after retries: {type(last_exc).__name__ if last_exc else 'unknown'}")


def run_mode(
    client: anthropic.Anthropic,
    model: str,
    mode: str,
    formatted: list[tuple[str, str]],
) -> str:
    if mode not in ANALYSIS_PROMPTS:
        raise ValueError(f"unknown mode: {mode}")
    task_prompt = ANALYSIS_PROMPTS[mode]
    batches = batch_by_chars(formatted, CHAR_BUDGET)
    log(f"  mode={mode}: {len(formatted)} transcripts -> {len(batches)} batch(es)")

    partials: list[str] = []
    for i, batch in enumerate(batches, start=1):
        joined = "\n".join(text for _, text in batch)
        labels = ", ".join(label for label, _ in batch)
        log(f"  [{i}/{len(batches)}] sending {len(batch)} transcripts ({len(joined):,} chars): {labels[:120]}")
        user_msg = f"{task_prompt}\n\nTRANSCRIPTS:\n\n{joined}"
        partials.append(call_claude(client, model, SAI_VOICE_RULES, user_msg))

    if len(partials) == 1:
        return partials[0]

    log(f"  merging {len(partials)} partial outputs...")
    sections = "\n\n".join(f"--- PARTIAL {i+1} ---\n{p}" for i, p in enumerate(partials))
    merge_user = (
        f"ORIGINAL TASK:\n{task_prompt}\n\n{MERGE_PROMPT}\n\n{sections}"
    )
    return call_claude(client, model, SAI_VOICE_RULES, merge_user)


def write_output(mode: str, content: str, suffix: str | None) -> Path:
    ANALYSES_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"{mode}_{ts}"
    if suffix:
        name = f"{mode}_{suffix}_{ts}"
    out_path = ANALYSES_DIR / f"{name}.md"
    with out_path.open("w", encoding="utf-8") as f:
        f.write(content)
    return out_path


def preview(text: str, n: int = 5) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines[:n])


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run Claude analysis on Fathom transcripts.")
    p.add_argument(
        "--mode",
        required=True,
        choices=["frameworks", "objections", "ateeb_coaching", "scripts", "all"],
    )
    p.add_argument("--input", default=None, help="Comma-separated recording IDs to analyze.")
    p.add_argument("--output-name", default=None, help="Optional filename suffix.")
    p.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Claude model id. Default: {DEFAULT_MODEL}. Cheaper alt: {ALT_MODEL}.",
    )
    return p.parse_args()


def main() -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        log("[error] ANTHROPIC_API_KEY not set in environment or .env")
        return 2

    files = select_transcript_files(args.input)
    if not files:
        log("[error] no transcripts to analyze. Run pull_fathom.py first.")
        return 1
    log(f"Loaded {len(files)} transcript file(s).")

    formatted = load_formatted(files)
    if not formatted:
        log("[error] no readable transcripts after loading.")
        return 1

    client = anthropic.Anthropic(api_key=api_key)
    modes = ["frameworks", "objections", "ateeb_coaching", "scripts"] if args.mode == "all" else [args.mode]

    exit_code = 0
    for mode in modes:
        log(f"\n=== Running mode: {mode} (model={args.model}) ===")
        try:
            content = run_mode(client, args.model, mode, formatted)
        except RuntimeError as exc:
            log(f"[error] mode {mode} failed: {exc}")
            exit_code = 1
            continue
        out_path = write_output(mode, content, args.output_name)
        log(f"\nSaved: {out_path}")
        log("--- preview ---")
        log(preview(content))
        log("---------------")

    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log("\n[abort] interrupted by user")
        sys.exit(130)
