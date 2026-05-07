"""PHASE 4: 画像生成 — Nanobanana Pro API（Gemini）で投稿案3案に対応する画像を生成"""
import os
import json
import logging
import base64
import requests
from pathlib import Path

logger = logging.getLogger(__name__)

TMP_DIR = Path(__file__).parent.parent / "tmp"
IMAGES_DIR = TMP_DIR / "images"

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_MODEL = "gemini-2.0-flash-preview-image-generation"
IMAGE_LABELS = ["post_A", "post_B", "post_C"]

IMAGE_PROMPT_TEMPLATE = """
Xのソーシャルメディア投稿用のサムネイル画像を生成してください。
スタイル: モダン、ミニマル、日本語テキストを含む
テーマ: {post_theme}
テキスト: {hook_text}
アスペクト比: 1:1（1024x1024）
背景: グラデーションまたはダークテーマ
"""

TYPE_TO_THEME = {
    "拡散用": "viral growth, sharing, network spread",
    "保存用": "save, bookmark, knowledge storage",
    "エンゲージメント用": "community, question, engagement, interaction",
}


def generate_image(post: dict, label: str, dry_run: bool = False) -> str | None:
    out_path = IMAGES_DIR / f"{label}.png"

    if dry_run:
        # ダミー1x1透明PNGを作成（実際の画像生成はスキップ）
        dummy_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        out_path.write_bytes(dummy_png)
        logger.info(f"[DRY-RUN] ダミー画像を生成: {out_path}")
        return str(out_path)

    api_key = os.environ.get("GOOGLE_AI_API_KEY", "")
    if not api_key:
        logger.warning("GOOGLE_AI_API_KEY not set — skipping image generation")
        return None

    post_type = post.get("type", "")
    theme = TYPE_TO_THEME.get(post_type, "AI technology, business automation")
    hook = post.get("hook", post.get("text", "")[:30])
    prompt = IMAGE_PROMPT_TEMPLATE.format(post_theme=theme, hook_text=hook)

    for attempt in range(2):
        try:
            resp = requests.post(
                f"{GEMINI_BASE_URL}/models/{GEMINI_MODEL}:generateContent?key={api_key}",
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseModalities": ["IMAGE"],
                        "candidateCount": 1,
                    },
                },
                timeout=120,
            )
            resp.raise_for_status()
            data = resp.json()
            parts = data["candidates"][0]["content"]["parts"]
            for part in parts:
                if "inlineData" in part:
                    img_bytes = base64.b64decode(part["inlineData"]["data"])
                    out_path.write_bytes(img_bytes)
                    logger.info(f"画像生成完了: {out_path}")
                    return str(out_path)
        except Exception as e:
            logger.warning(f"Image generation attempt {attempt + 1} failed: {e}")
            if attempt == 1:
                logger.warning(f"画像生成失敗（{label}）— 画像なしで継続")
    return None


def run(posts: list, dry_run: bool = False) -> dict:
    logger.info("=== PHASE 4: 画像生成 開始 ===")
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    image_paths = {}
    for i, (post, label) in enumerate(zip(posts, IMAGE_LABELS)):
        logger.info(f"画像生成中: {label} ({post.get('type', '')})")
        path = generate_image(post, label, dry_run=dry_run)
        image_paths[label] = path

    summary = {
        "phase": 4,
        "images_generated": sum(1 for v in image_paths.values() if v),
        "image_paths": image_paths,
    }
    logger.info(f"PHASE 4 完了: {summary}")
    return summary, image_paths
