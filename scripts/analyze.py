"""PHASE 2: NotebookLM分析 — report / mind-map 生成"""
import os
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

TMP_DIR = Path(__file__).parent.parent / "tmp"
REPORT_PATH = TMP_DIR / "report.md"
MINDMAP_PATH = TMP_DIR / "mindmap.json"
TIMEOUT_SECONDS = 120


def generate_report(dry_run: bool = False) -> str:
    if dry_run:
        sample = (
            "# 分析レポート（DRY-RUN）\n\n"
            "## 今日のトレンドサマリー\n"
            "- AIエージェント自動化が引き続き注目を集めている\n"
            "- ECとAIの融合によるコスト削減事例が増加\n"
            "- Shopify AIツールの新機能がリリース\n\n"
            "## キーポイント\n"
            "1. 一人EC事業者向けAI自動化の需要増\n"
            "2. X（Twitter）アルゴリズムの保存・拡散軸シフト\n"
            "3. 画像生成AIのコスト低下が加速\n"
        )
        REPORT_PATH.write_text(sample, encoding="utf-8")
        logger.info(f"[DRY-RUN] Report written to {REPORT_PATH}")
        return sample

    try:
        result = subprocess.run(
            ["notebooklm", "generate", "report", "--wait"],
            capture_output=True, text=True, timeout=TIMEOUT_SECONDS
        )
        if result.returncode == 0:
            REPORT_PATH.write_text(result.stdout, encoding="utf-8")
            logger.info(f"Report saved to {REPORT_PATH}")
            return result.stdout
        else:
            logger.warning(f"notebooklm report failed: {result.stderr}")
            return ""
    except subprocess.TimeoutExpired:
        logger.warning(f"notebooklm report timed out after {TIMEOUT_SECONDS}s — skipping")
        return ""
    except Exception as e:
        logger.warning(f"notebooklm report error: {e}")
        return ""


def generate_mindmap(dry_run: bool = False) -> dict:
    if dry_run:
        sample = {
            "center": "AI×EC自動化 2026-04-26",
            "branches": [
                {"topic": "AIエージェント", "items": ["自律実行", "コスト削減", "Shopify連携"]},
                {"topic": "Xアルゴリズム", "items": ["保存重視", "拡散フック", "エンゲージメント"]},
                {"topic": "画像生成AI", "items": ["低コスト化", "1024x1024最適", "サムネ自動生成"]},
            ]
        }
        import json
        MINDMAP_PATH.write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"[DRY-RUN] Mindmap written to {MINDMAP_PATH}")
        return sample

    try:
        result = subprocess.run(
            ["notebooklm", "generate", "mind-map", "--json"],
            capture_output=True, text=True, timeout=TIMEOUT_SECONDS
        )
        if result.returncode == 0:
            import json
            data = json.loads(result.stdout)
            MINDMAP_PATH.write_text(result.stdout, encoding="utf-8")
            logger.info(f"Mindmap saved to {MINDMAP_PATH}")
            return data
        else:
            logger.warning(f"notebooklm mindmap failed: {result.stderr}")
            return {}
    except subprocess.TimeoutExpired:
        logger.warning(f"notebooklm mindmap timed out — skipping")
        return {}
    except Exception as e:
        logger.warning(f"notebooklm mindmap error: {e}")
        return {}


def load_raw_text_fallback() -> str:
    """NotebookLM失敗時: 収集済みのraw textを直接返す"""
    tweets_path = TMP_DIR / "tweets_raw.txt"
    if tweets_path.exists():
        return tweets_path.read_text(encoding="utf-8")
    return ""


def _select_notebook(dry_run: bool = False) -> bool:
    notebook_id = os.environ.get("NOTEBOOK_ID", "")
    if not notebook_id:
        return False
    if dry_run:
        return True
    try:
        result = subprocess.run(
            ["notebooklm", "use", notebook_id],
            capture_output=True, text=True, timeout=30
        )
        return result.returncode == 0
    except Exception:
        return False


def run(dry_run: bool = False) -> dict:
    logger.info("=== PHASE 2: NotebookLM分析 開始 ===")
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    _select_notebook(dry_run=dry_run)

    report = generate_report(dry_run=dry_run)
    mindmap = generate_mindmap(dry_run=dry_run)

    if not report:
        logger.warning("Report生成失敗 — raw textフォールバックを使用")
        report = load_raw_text_fallback()

    summary = {
        "phase": 2,
        "report_generated": bool(report),
        "mindmap_generated": bool(mindmap),
        "report_path": str(REPORT_PATH) if report else None,
        "fallback_used": not bool(report),
    }
    logger.info(f"PHASE 2 完了: {summary}")
    return summary, report
