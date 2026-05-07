"""メインパイプライン実行スクリプト — xflow-ai"""
import sys
import os
import json
import logging
import argparse
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# .env 読み込み
load_dotenv(Path(__file__).parent.parent / ".env")

# ログ設定
LOG_DIR = Path(__file__).parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
log_file = LOG_DIR / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8"),
    ],
)
logger = logging.getLogger("run_pipeline")

# スクリプトディレクトリをパスに追加
sys.path.insert(0, str(Path(__file__).parent))

import collect
import analyze
import generate
import image_gen
import notion_save

DAILY_COST_LIMIT = 5.0  # USD


def check_env(dry_run: bool) -> list[str]:
    """必要な環境変数をチェックし、欠けているものを返す"""
    required = {
        "XAI_API_KEY": "Grok API（ツイート収集・コンテンツ生成）",
        "GOOGLE_AI_API_KEY": "Nanobanana Pro API（画像生成）",
        "NOTION_API_KEY": "Notion API（下書き保存）",
        "NOTION_DRAFT_DB_ID": "Notion データベースID",
    }
    missing = []
    for key, desc in required.items():
        if not os.environ.get(key):
            missing.append(f"  - {key}: {desc}")
    return missing


def run_pipeline(dry_run: bool = False, date_override: str | None = None) -> dict:
    run_date = date_override or datetime.now().strftime("%Y-%m-%d")
    mode = "DRY-RUN" if dry_run else "本番"
    logger.info(f"{'='*60}")
    logger.info(f"xflow-ai パイプライン開始 [{mode}] 対象日: {run_date}")
    logger.info(f"{'='*60}")

    # 環境変数チェック
    missing_keys = check_env(dry_run)
    if missing_keys and not dry_run:
        logger.error("本番実行に必要な環境変数が不足しています:")
        for m in missing_keys:
            logger.error(m)
        logger.error("本番実行を中止します。.env ファイルを確認してください。")
        sys.exit(1)
    elif missing_keys:
        logger.warning("以下の環境変数が未設定です（DRY-RUNなので続行）:")
        for m in missing_keys:
            logger.warning(m)

    phase_results = {}
    errors = []

    # ── PHASE 1: 情報収集 ──────────────────────────────────────
    try:
        p1 = collect.run(dry_run=dry_run)
        phase_results["phase1"] = p1
    except Exception as e:
        logger.error(f"PHASE 1 致命的エラー: {e}")
        errors.append(f"PHASE1: {e}")
        phase_results["phase1"] = {"error": str(e)}

    # ── PHASE 2: NotebookLM分析 ────────────────────────────────
    try:
        p2, report = analyze.run(dry_run=dry_run)
        phase_results["phase2"] = p2
    except Exception as e:
        logger.error(f"PHASE 2 致命的エラー: {e}")
        errors.append(f"PHASE2: {e}")
        phase_results["phase2"] = {"error": str(e)}
        report = ""

    # ── PHASE 3: コンテンツ生成 ───────────────────────────────
    try:
        p3, posts = generate.run(report=report, dry_run=dry_run)
        phase_results["phase3"] = p3
    except Exception as e:
        logger.error(f"PHASE 3 致命的エラー: {e}")
        errors.append(f"PHASE3: {e}")
        phase_results["phase3"] = {"error": str(e)}
        posts = []

    if not posts:
        logger.error("投稿案が生成されませんでした — パイプラインを中止します")
        _save_final_log(phase_results, errors, dry_run)
        sys.exit(1)

    # ── PHASE 4: 画像生成 ──────────────────────────────────────
    try:
        p4, image_paths = image_gen.run(posts=posts, dry_run=dry_run)
        phase_results["phase4"] = p4
    except Exception as e:
        logger.error(f"PHASE 4 エラー（継続）: {e}")
        errors.append(f"PHASE4: {e}")
        phase_results["phase4"] = {"error": str(e)}
        image_paths = {}

    # ── PHASE 5: Notion下書き保存 ─────────────────────────────
    try:
        p5 = notion_save.run(posts=posts, image_paths=image_paths, dry_run=dry_run)
        phase_results["phase5"] = p5
    except Exception as e:
        logger.error(f"PHASE 5 致命的エラー: {e}")
        errors.append(f"PHASE5: {e}")
        phase_results["phase5"] = {"error": str(e)}

    # ── 最終サマリー ──────────────────────────────────────────
    _save_final_log(phase_results, errors, dry_run)

    logger.info(f"{'='*60}")
    logger.info(f"パイプライン完了 [{mode}]")
    if errors:
        logger.warning(f"エラー発生: {len(errors)} 件")
        for e in errors:
            logger.warning(f"  {e}")
    else:
        logger.info("全フェーズ正常完了")
    logger.info(f"ログファイル: {log_file}")
    logger.info(f"{'='*60}")

    return phase_results


def _save_final_log(phase_results: dict, errors: list, dry_run: bool) -> None:
    log_data = {
        "timestamp": datetime.now().isoformat(),
        "dry_run": dry_run,
        "phases": phase_results,
        "errors": errors,
    }
    log_path = Path(__file__).parent.parent / "tmp" / "execution_log.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"実行ログ: {log_path}")


def main():
    parser = argparse.ArgumentParser(description="xflow-ai パイプライン実行")
    parser.add_argument("--dry-run", action="store_true", help="ドライランモード（API呼び出しなし）")
    parser.add_argument("--date", type=str, help="対象日付 YYYY-MM-DD（省略時は今日）")
    parser.add_argument("--phase", type=int, choices=[1, 2, 3, 4, 5], help="特定フェーズのみ実行")
    args = parser.parse_args()

    run_pipeline(dry_run=args.dry_run, date_override=args.date)


if __name__ == "__main__":
    main()
