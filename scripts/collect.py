"""PHASE 1: 情報収集 — sources.yaml + Grokツイート取得 → NotebookLM格納"""
import os
import yaml
import json
import logging
import requests
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

SOURCES_FILE = Path(__file__).parent.parent / "sources.yaml"
WATCH_ACCOUNTS_FILE = Path(__file__).parent.parent / "watch_accounts.yaml"
TMP_DIR = Path(__file__).parent.parent / "tmp"

XAI_BASE_URL = "https://api.x.ai/v1"
XAI_MODEL_COLLECT = "grok-4.1-fast-non-reasoning"


def load_sources() -> list:
    with open(SOURCES_FILE) as f:
        data = yaml.safe_load(f)
    return data.get("sources", [])


def load_watch_accounts() -> list:
    with open(WATCH_ACCOUNTS_FILE) as f:
        data = yaml.safe_load(f)
    return data.get("accounts", [])


def _select_notebook(dry_run: bool = False) -> bool:
    notebook_id = os.environ.get("NOTEBOOK_ID", "")
    if not notebook_id:
        logger.warning("NOTEBOOK_ID not set — skipping notebooklm operations")
        return False
    if dry_run:
        logger.info(f"[DRY-RUN] notebooklm use {notebook_id[:8]}...")
        return True
    try:
        import subprocess
        result = subprocess.run(
            ["notebooklm", "use", notebook_id],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            logger.info(f"NotebookLM ノートブック選択完了: {notebook_id[:8]}...")
            return True
        logger.warning(f"notebooklm use failed: {result.stderr}")
        return False
    except Exception as e:
        logger.warning(f"notebooklm use error: {e}")
        return False


def add_sources_to_notebooklm(sources: list, dry_run: bool = False) -> dict:
    results = {"success": [], "failed": []}
    for src in sources:
        url_or_path = src.get("url") or src.get("path", "")
        label = src.get("label", url_or_path)
        if dry_run:
            logger.info(f"[DRY-RUN] notebooklm source add: {label} ({url_or_path})")
            results["success"].append(label)
            continue
        try:
            import subprocess
            result = subprocess.run(
                ["notebooklm", "source", "add", url_or_path],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                logger.info(f"Added source: {label}")
                results["success"].append(label)
            else:
                logger.warning(f"Failed to add source {label}: {result.stderr}")
                results["failed"].append({"label": label, "error": result.stderr})
        except Exception as e:
            logger.warning(f"Error adding source {label}: {e}")
            results["failed"].append({"label": label, "error": str(e)})
    return results


def fetch_tweets_via_grok(accounts: list, dry_run: bool = False) -> str:
    api_key = os.environ.get("XAI_API_KEY", "")
    if dry_run:
        logger.info(f"[DRY-RUN] Grok API tweet fetch for {len(accounts)} accounts")
        sample = "\n".join([
            f"【{acc['label']}】({acc['handle']})\n"
            f"  - 2026-04-26 08:00 サンプルツイート（DRY-RUN）\n"
            for acc in accounts
        ])
        return sample

    if not api_key:
        logger.warning("XAI_API_KEY not set — skipping tweet fetch")
        return ""

    handles = [acc["handle"] for acc in accounts]
    prompt = (
        "以下のXアカウントの直近24時間の投稿を取得・要約してください。\n"
        "要約形式: アカウント名、投稿日時、本文（140字以内）、エンゲージメント概算\n\n"
        f"対象アカウント: {', '.join(handles)}"
    )

    try:
        resp = requests.post(
            f"{XAI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": XAI_MODEL_COLLECT,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 2000,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        logger.warning(f"Grok tweet fetch failed: {e}")
        return ""


def save_tweets_to_notebooklm(tweet_text: str, dry_run: bool = False) -> bool:
    tweet_path = TMP_DIR / "tweets_raw.txt"
    tweet_path.write_text(tweet_text, encoding="utf-8")

    if dry_run:
        logger.info(f"[DRY-RUN] Save tweets to {tweet_path} and add to NotebookLM")
        return True

    try:
        import subprocess
        result = subprocess.run(
            ["notebooklm", "source", "add", str(tweet_path)],
            capture_output=True, text=True, timeout=60
        )
        return result.returncode == 0
    except Exception as e:
        logger.warning(f"Failed to add tweets to NotebookLM: {e}")
        return False


def run(dry_run: bool = False) -> dict:
    logger.info("=== PHASE 1: 情報収集 開始 ===")
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    sources = load_sources()
    accounts = load_watch_accounts()
    logger.info(f"ソース数: {len(sources)}, ウォッチアカウント数: {len(accounts)}")

    _select_notebook(dry_run=dry_run)

    source_results = add_sources_to_notebooklm(sources, dry_run=dry_run)
    tweet_text = fetch_tweets_via_grok(accounts, dry_run=dry_run)
    tweet_saved = save_tweets_to_notebooklm(tweet_text, dry_run=dry_run) if tweet_text else False

    summary = {
        "phase": 1,
        "sources_added": len(source_results["success"]),
        "sources_failed": len(source_results["failed"]),
        "tweets_fetched": bool(tweet_text),
        "tweets_saved_to_notebooklm": tweet_saved,
        "errors": source_results["failed"],
    }
    logger.info(f"PHASE 1 完了: {summary}")
    return summary
