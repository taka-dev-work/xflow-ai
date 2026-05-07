"""PHASE 5: Notion下書き保存 — Notion APIで3案を一括登録"""
import os
import json
import logging
import requests
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

TMP_DIR = Path(__file__).parent.parent / "tmp"
NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def get_headers() -> dict:
    api_key = os.environ.get("NOTION_API_KEY", "")
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Notion-Version": NOTION_VERSION,
    }


def build_page_properties(post: dict, label: str, today: str, image_path: str | None) -> dict:
    post_type = post.get("type", "")
    text = post.get("text", "")
    hashtags = post.get("hashtags", [])

    return {
        "タイトル": {
            "title": [{"text": {"content": f"{today} 投稿案{label[-1].upper()}（{post_type}）"}}]
        },
        "ステータス": {"select": {"name": "下書き"}},
        "投稿タイプ": {"select": {"name": post_type}},
        "本文": {"rich_text": [{"text": {"content": text}}]},
        "ハッシュタグ": {
            "multi_select": [{"name": tag.lstrip("#")} for tag in hashtags]
        },
        "生成日": {"date": {"start": today}},
    }


def create_notion_page(
    database_id: str, properties: dict, dry_run: bool = False
) -> dict | None:
    if dry_run:
        logger.info(f"[DRY-RUN] Notion ページ作成: {properties['タイトル']['title'][0]['text']['content']}")
        return {"id": "dry-run-page-id", "url": "https://notion.so/dry-run"}

    api_key = os.environ.get("NOTION_API_KEY", "")
    if not api_key:
        logger.warning("NOTION_API_KEY not set — skipping Notion save")
        return None

    try:
        resp = requests.post(
            f"{NOTION_API_BASE}/pages",
            headers=get_headers(),
            json={
                "parent": {"database_id": database_id},
                "properties": properties,
            },
            timeout=30,
        )
        resp.raise_for_status()
        page = resp.json()
        logger.info(f"Notion ページ作成完了: {page.get('url', '')}")
        return page
    except Exception as e:
        logger.warning(f"Notion page creation failed: {e}")
        return None


def save_execution_log(log_data: dict, dry_run: bool = False) -> None:
    log_db_id = os.environ.get("NOTION_LOG_DB_ID", "")
    if not log_db_id or dry_run:
        log_path = TMP_DIR / "execution_log.json"
        log_path.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"実行ログを {log_path} に保存")
        return

    # Notion実行ログDBへの書き込み（オプション）
    try:
        today = date.today().isoformat()
        props = {
            "タイトル": {"title": [{"text": {"content": f"{today} パイプライン実行ログ"}}]},
            "実行結果": {"rich_text": [{"text": {"content": json.dumps(log_data, ensure_ascii=False)}}]},
            "実行日": {"date": {"start": today}},
        }
        requests.post(
            f"{NOTION_API_BASE}/pages",
            headers=get_headers(),
            json={"parent": {"database_id": log_db_id}, "properties": props},
            timeout=30,
        )
    except Exception as e:
        logger.warning(f"Execution log save failed: {e}")


def run(posts: list, image_paths: dict, dry_run: bool = False) -> dict:
    logger.info("=== PHASE 5: Notion下書き保存 開始 ===")

    database_id = os.environ.get("NOTION_DRAFT_DB_ID", "")
    if not database_id:
        logger.error("NOTION_DRAFT_DB_ID not set")
        return {"phase": 5, "pages_created": 0, "errors": ["NOTION_DRAFT_DB_ID not set"]}

    today = date.today().isoformat()
    labels = ["post_A", "post_B", "post_C"]
    created = []
    errors = []

    for post, label in zip(posts, labels):
        image_path = image_paths.get(label)
        props = build_page_properties(post, label, today, image_path)
        page = create_notion_page(database_id, props, dry_run=dry_run)
        if page:
            created.append({"label": label, "type": post.get("type"), "url": page.get("url")})
        else:
            errors.append({"label": label, "error": "page creation failed"})

    summary = {
        "phase": 5,
        "pages_created": len(created),
        "pages": created,
        "errors": errors,
    }
    logger.info(f"PHASE 5 完了: {summary}")
    return summary
