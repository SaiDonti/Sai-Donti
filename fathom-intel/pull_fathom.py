#!/usr/bin/env python3
"""Pull Fathom recordings + transcripts, filter by title keywords, save locally.

Usage:
    python pull_fathom.py --keywords "AllWin,discovery,Brian" --limit 100
    python pull_fathom.py --keywords "AllWin" --since 2026-04-01
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Iterable

import requests
from dotenv import load_dotenv

FATHOM_BASE_URL = "https://api.fathom.ai/external/v1"
RATE_LIMIT_SLEEP = 1.1  # seconds between calls; stays under 60/min
RATE_LIMIT_BACKOFF = 60  # seconds to wait on a 429
MAX_429_RETRIES = 3

ROOT = Path(__file__).resolve().parent
TRANSCRIPTS_DIR = ROOT / "transcripts"
INDEX_PATH = ROOT / "index.json"


def log(msg: str) -> None:
    print(msg, flush=True)


def load_index() -> dict[str, Any]:
    if INDEX_PATH.exists():
        try:
            with INDEX_PATH.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "recordings" in data:
                return data
        except json.JSONDecodeError:
            log("[warn] index.json was malformed; starting fresh")
    return {"recordings": []}


def save_index(index: dict[str, Any]) -> None:
    with INDEX_PATH.open("w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)


def already_pulled_ids(index: dict[str, Any]) -> set[str]:
    return {str(r.get("id")) for r in index.get("recordings", []) if r.get("id")}


def match_keywords(title: str, keywords: list[str]) -> list[str]:
    if not title:
        return []
    lowered = title.lower()
    return [kw for kw in keywords if kw.lower() in lowered]


class FathomClient:
    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError("FATHOM_API_KEY is missing")
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-Api-Key": api_key,
                "Accept": "application/json",
                "User-Agent": "fathom-intel/1.0",
            }
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{FATHOM_BASE_URL}{path}"
        attempts = 0
        while True:
            attempts += 1
            try:
                resp = self._session.request(method, url, timeout=30, **kwargs)
            except requests.RequestException as exc:
                # Scrub exception text of any header values; never log api key.
                raise RuntimeError(f"network error calling {path}: {type(exc).__name__}") from None
            if resp.status_code == 429 and attempts <= MAX_429_RETRIES:
                log(f"[warn] 429 from Fathom on {path}; backing off {RATE_LIMIT_BACKOFF}s")
                time.sleep(RATE_LIMIT_BACKOFF)
                continue
            return resp

    def list_recordings(self, since: str | None = None) -> Iterable[dict[str, Any]]:
        """Yield recording dicts page by page until exhausted."""
        params: dict[str, Any] = {}
        if since:
            params["since"] = since
        cursor: str | None = None
        while True:
            page_params = dict(params)
            if cursor:
                page_params["cursor"] = cursor
            resp = self._request("GET", "/recordings", params=page_params)
            time.sleep(RATE_LIMIT_SLEEP)
            if resp.status_code != 200:
                raise RuntimeError(f"GET /recordings failed: {resp.status_code} {resp.text[:200]}")
            payload = resp.json()
            items = payload.get("recordings") or payload.get("data") or payload.get("items") or []
            if isinstance(payload, list):
                items = payload
            for item in items:
                yield item
            cursor = (
                payload.get("next_cursor")
                or payload.get("nextCursor")
                or (payload.get("pagination") or {}).get("next_cursor")
            )
            if not cursor:
                break

    def get_transcript(self, recording_id: str) -> list[dict[str, Any]]:
        resp = self._request("GET", f"/recordings/{recording_id}/transcript")
        time.sleep(RATE_LIMIT_SLEEP)
        if resp.status_code != 200:
            raise RuntimeError(f"transcript fetch failed: {resp.status_code}")
        payload = resp.json()
        if isinstance(payload, list):
            segments = payload
        else:
            segments = payload.get("transcript") or payload.get("segments") or payload.get("data") or []
        normalized: list[dict[str, Any]] = []
        for seg in segments:
            if not isinstance(seg, dict):
                continue
            normalized.append(
                {
                    "speaker": seg.get("speaker") or seg.get("speaker_name") or seg.get("name") or "Unknown",
                    "text": seg.get("text") or seg.get("content") or "",
                    "timestamp": seg.get("timestamp") or seg.get("start") or seg.get("time") or "",
                }
            )
        return normalized


def pick(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def normalize_attendees(raw: Any) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        out = []
        for a in raw:
            if isinstance(a, str):
                out.append(a)
            elif isinstance(a, dict):
                name = a.get("name") or a.get("display_name") or a.get("email")
                if name:
                    out.append(name)
        return out
    if isinstance(raw, str):
        return [raw]
    return []


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Pull Fathom recordings and transcripts.")
    p.add_argument(
        "--keywords",
        required=True,
        help="Comma-separated keywords; case-insensitive substring match against recording title.",
    )
    p.add_argument("--limit", type=int, default=50, help="Max recordings to pull this run.")
    p.add_argument("--since", default=None, help="ISO date (YYYY-MM-DD); only list recordings after this.")
    return p.parse_args()


def main() -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args()
    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    if not keywords:
        log("[error] no keywords provided")
        return 2

    api_key = os.environ.get("FATHOM_API_KEY", "")
    if not api_key:
        log("[error] FATHOM_API_KEY not set in environment or .env")
        return 2

    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    index = load_index()
    pulled_ids = already_pulled_ids(index)
    pulled_count = 0

    try:
        client = FathomClient(api_key)
    except ValueError as exc:
        log(f"[error] {exc}")
        return 2

    # First pass: collect matching recordings up to the limit.
    matches: list[tuple[dict[str, Any], list[str]]] = []
    try:
        for rec in client.list_recordings(since=args.since):
            rec_id = str(pick(rec, "id", "recording_id", "uuid", default="") or "")
            if not rec_id:
                continue
            title = pick(rec, "title", "name", "meeting_title", default="") or ""
            matched = match_keywords(title, keywords)
            if not matched:
                continue
            if rec_id in pulled_ids:
                log(f"[skip] already in index: {rec_id} ({title})")
                continue
            matches.append((rec, matched))
            if len(matches) >= args.limit:
                break
    except RuntimeError as exc:
        log(f"[error] listing recordings: {exc}")
        return 1

    total = len(matches)
    if total == 0:
        log("No new matching recordings found.")
        save_index(index)
        return 0

    log(f"Found {total} new matching recordings. Fetching transcripts...")

    for i, (rec, matched_kw) in enumerate(matches, start=1):
        rec_id = str(pick(rec, "id", "recording_id", "uuid"))
        title = pick(rec, "title", "name", "meeting_title", default="") or ""
        date = pick(rec, "date", "started_at", "created_at", "recorded_at", default="") or ""
        duration = pick(rec, "duration", "duration_seconds", "length", default=None)
        attendees = normalize_attendees(
            pick(rec, "attendees", "participants", "invitees", default=[])
        )

        log(f"[{i}/{total}] Pulling: {title!r}")
        try:
            transcript = client.get_transcript(rec_id)
        except RuntimeError as exc:
            log(f"  [warn] transcript fetch failed for {rec_id}: {exc}; skipping")
            continue

        if not transcript:
            log(f"  [warn] empty transcript for {rec_id}; skipping save")
            continue

        record = {
            "id": rec_id,
            "title": title,
            "date": date,
            "duration": duration,
            "attendees": attendees,
            "transcript": transcript,
        }
        out_path = TRANSCRIPTS_DIR / f"{rec_id}.json"
        try:
            with out_path.open("w", encoding="utf-8") as f:
                json.dump(record, f, indent=2, ensure_ascii=False)
        except OSError as exc:
            log(f"  [warn] could not write {out_path.name}: {exc}; skipping")
            continue

        index["recordings"].append(
            {
                "id": rec_id,
                "title": title,
                "date": date,
                "keywords_matched": matched_kw,
                "file_path": str(out_path.relative_to(ROOT)),
            }
        )
        pulled_ids.add(rec_id)
        pulled_count += 1
        save_index(index)
        log(f"  Pulled: {title!r}")

    log(f"\nDone. Pulled {pulled_count} new recordings; index now has {len(index['recordings'])} total.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log("\n[abort] interrupted by user")
        sys.exit(130)
