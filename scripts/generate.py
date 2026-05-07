"""PHASE 3: コンテンツ生成 — Grok APIでX投稿案3案 + note記事生成"""
import os
import json
import logging
import requests
from pathlib import Path

logger = logging.getLogger(__name__)

TMP_DIR = Path(__file__).parent.parent / "tmp"
NOTE_ARTICLE_PATH = TMP_DIR / "note_article.md"
POSTS_PATH = TMP_DIR / "posts.json"

XAI_BASE_URL = "https://api.x.ai/v1"
XAI_MODEL_GENERATE = "grok-4.1-fast-reasoning"

SYSTEM_PROMPT = """
あなたはXのアルゴリズムを深く理解したコンテンツストラテジストです。
2026年現在のXのアルゴリズムに最適化された投稿案を生成してください。

制約:
- 日本語で生成（英語版が必要な場合は別途指定）
- 各投稿は140字以内
- ハッシュタグは最大2個
- 改行を効果的に使う

出力形式（JSON）:
{
  "posts": [
    {"type": "拡散用", "text": "...", "hashtags": [...], "hook": "冒頭の一文"},
    {"type": "保存用", "text": "...", "hashtags": [...], "hook": "冒頭の一文"},
    {"type": "エンゲージメント用", "text": "...", "hashtags": [...], "hook": "冒頭の一文"}
  ]
}
"""

USER_PROMPT_TEMPLATE = """
以下の分析レポートをもとに、今日のX投稿案を3種類生成してください。

<report>
{report_content}
</report>

<context>
投稿者: @takaxai（AIとEC自動化の専門家、一人EC×AIサービス展開中）
ターゲット: EC事業者、AIに興味あるビジネスパーソン
トーン: 専門的だが親しみやすい、実践的な価値提供
</context>
"""

NOTE_PROMPT_TEMPLATE = """
以下の分析レポートをもとに、noteの記事を1,500〜2,000字で作成してください。

<report>
{report_content}
</report>

構成:
- タイトル（キャッチーで検索されやすい）
- リード文（200字以内）
- 本文（3〜4セクション）
- まとめ（200字以内）

対象読者: EC事業者・AIに興味のあるビジネスパーソン
トーン: 実践的、具体的、親しみやすい
"""


def generate_posts_via_grok(report: str, dry_run: bool = False) -> list:
    api_key = os.environ.get("XAI_API_KEY", "")

    if dry_run:
        logger.info("[DRY-RUN] Grok API X投稿案生成をスキップ")
        posts = [
            {
                "type": "拡散用",
                "text": "【AI×EC自動化の現実】\n一人ECで月30時間削減した方法を公開\n\nShopify×AIで実現した3つの自動化\n① 在庫管理\n② 顧客対応\n③ SNS投稿\n\n小さく始めて大きく育てる",
                "hashtags": ["#EC自動化", "#AI活用"],
                "hook": "【AI×EC自動化の現実】",
            },
            {
                "type": "保存用",
                "text": "保存必須📌\n\nAIで自動化できるEC業務リスト\n\n✅ 商品説明文生成\n✅ メール返信下書き\n✅ SNS投稿スケジュール\n✅ 売上レポート分析\n✅ 広告コピー作成\n\n全部で月15万円相当の作業",
                "hashtags": ["#EC自動化", "#AI副業"],
                "hook": "保存必須📌",
            },
            {
                "type": "エンゲージメント用",
                "text": "質問です🙋\n\nEC運営で一番時間がかかる作業は？\n\nA. 商品登録・更新\nB. 顧客対応・メール\nC. SNS・マーケティング\nD. 在庫・発注管理\n\nAIで全部解決できます👇",
                "hashtags": ["#EC運営", "#AI自動化"],
                "hook": "質問です🙋",
            },
        ]
        POSTS_PATH.write_text(json.dumps({"posts": posts}, ensure_ascii=False, indent=2), encoding="utf-8")
        return posts

    if not api_key:
        logger.warning("XAI_API_KEY not set — using fallback posts")
        return []

    user_prompt = USER_PROMPT_TEMPLATE.format(report_content=report[:3000])

    try:
        resp = requests.post(
            f"{XAI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": XAI_MODEL_GENERATE,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": 2000,
                "response_format": {"type": "json_object"},
            },
            timeout=60,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        posts = data.get("posts", [])
        POSTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"X投稿案 {len(posts)} 件生成完了")
        return posts
    except Exception as e:
        logger.warning(f"Grok posts generation failed: {e}")
        return []


def generate_note_article(report: str, dry_run: bool = False) -> str:
    api_key = os.environ.get("XAI_API_KEY", "")

    if dry_run:
        article = (
            "# AIとEC自動化で変わる一人事業の未来（DRY-RUN）\n\n"
            "2026年、AIツールの進化により一人EC事業者でも大規模な自動化が現実になってきた。\n\n"
            "## 自動化できる3つの領域\n..."
        )
        NOTE_ARTICLE_PATH.write_text(article, encoding="utf-8")
        logger.info(f"[DRY-RUN] Note記事を {NOTE_ARTICLE_PATH} に保存")
        return article

    if not api_key:
        logger.warning("XAI_API_KEY not set — skipping note article generation")
        return ""

    prompt = NOTE_PROMPT_TEMPLATE.format(report_content=report[:3000])

    try:
        resp = requests.post(
            f"{XAI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": XAI_MODEL_GENERATE,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 3000,
            },
            timeout=90,
        )
        resp.raise_for_status()
        article = resp.json()["choices"][0]["message"]["content"]
        NOTE_ARTICLE_PATH.write_text(article, encoding="utf-8")
        logger.info(f"Note記事を {NOTE_ARTICLE_PATH} に保存")
        return article
    except Exception as e:
        logger.warning(f"Note article generation failed: {e}")
        return ""


def run(report: str, dry_run: bool = False) -> dict:
    logger.info("=== PHASE 3: コンテンツ生成 開始 ===")
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    posts = generate_posts_via_grok(report, dry_run=dry_run)
    note_article = generate_note_article(report, dry_run=dry_run)

    summary = {
        "phase": 3,
        "posts_generated": len(posts),
        "note_article_generated": bool(note_article),
        "posts": posts,
    }
    logger.info(f"PHASE 3 完了: {summary}")
    return summary, posts
