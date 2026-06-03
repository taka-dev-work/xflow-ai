# xflow-ai
Open-source framework for building reliable AI-assisted development workflows.
xflow-ai helps developers design, manage, and automate human-AI collaboration patterns using modern coding agents.

## Why xflow-ai?

AI coding agents are becoming powerful, but developers face new challenges:

- Context management
- Prompt consistency
- Code review reliability
- Agent coordination
- Workflow automation

xflow-ai provides reusable patterns and tools to solve these problems.

Grok を使った **X（旧Twitter）投稿全自動化パイプライン**。
情報収集・分析・投稿案生成・画像生成・Notion保存を毎日 AM 7:00 に自動実行します。

---

## パイプライン概要

```
① 収集   Grok live search で Web記事・Xツイートを自動収集
② 分析   Grok がトレンドレポートを生成
③ 生成   Grok が X投稿案3種 + note記事を生成
④ 画像   Aurora（xAI）が投稿用サムネイルを3枚生成
⑤ 保存   Notion データベースに下書きとして一括登録
```

毎日の出力物：
- X 投稿案 3種（拡散用 / 保存用 / エンゲージメント用）
- note 記事（1,500〜2,000字）
- 投稿用画像 3枚（1024×1024）

---

## 必要なもの

| サービス | 用途 | 取得先 |
|---------|------|--------|
| xAI API キー | Grok + Aurora 画像生成 | [console.x.ai](https://console.x.ai/) |
| Notion API キー | 下書き保存 | [notion.so/my-integrations](https://www.notion.so/my-integrations) |
| Notion データベース ID | 投稿案の保存先 | Notion DB URL から取得 |

> **xAI クレジット**: 1回の実行コストは約 $0.01。$5 購入で約 500回実行できます。

---

## セットアップ

### 1. リポジトリをクローン

```bash
git clone https://github.com/taka-dev-work/xflow-ai
cd xflow-ai
```

### 2. 依存パッケージをインストール

```bash
pip install requests python-dotenv pyyaml
```

### 3. 環境変数を設定

```bash
cp .env.example .env
```

`.env` を開いて各キーを記入：

```env
XAI_API_KEY=xai-xxxxxxxxxx
NOTION_API_KEY=secret_xxxxxxxxxx
NOTION_DRAFT_DB_ID=xxxxxxxxxx
```

### 4. 収集ソースを設定

`sources.yaml` に読み込ませたい Web サイト・YouTube を追加：

```yaml
sources:
  - type: web
    url: https://techcrunch.com/category/artificial-intelligence/
    label: "TechCrunch AI"

  - type: youtube
    url: https://www.youtube.com/watch?v=XXXXXXXXX
    label: "チャンネル名"
```

`watch_accounts.yaml` にウォッチしたい X アカウントを追加：

```yaml
accounts:
  - handle: "@OpenAI"
    label: "OpenAI公式"
```

### 5. ドライランで動作確認

```bash
python scripts/run_pipeline.py --dry-run
```

全フェーズが `完了` と表示されれば OK。

### 6. 本番実行

```bash
python scripts/run_pipeline.py
```

---

## 毎日自動実行（cron 設定）

```bash
crontab -e
```

以下を追記（UTC 22:00 = JST 翌 07:00）：

```
0 22 * * * cd /path/to/xflow-ai && python scripts/run_pipeline.py >> logs/cron.log 2>&1
```

---

## Notion データベースの準備

以下のプロパティを持つデータベースを Notion に作成してください：

| プロパティ名 | 型 |
|------------|-----|
| タイトル | タイトル |
| ステータス | セレクト（下書き / 承認済み / 投稿済み） |
| 投稿タイプ | セレクト（拡散用 / 保存用 / エンゲージメント用） |
| 本文 | テキスト |
| ハッシュタグ | マルチセレクト |
| 生成日 | 日付 |

作成後、データベースの URL から ID を取得して `.env` の `NOTION_DRAFT_DB_ID` に設定。

```
https://www.notion.so/xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx?v=...
                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                       この部分が NOTION_DRAFT_DB_ID
```

---

## ファイル構成

```
xflow-ai/
├── .env.example          # 環境変数テンプレート
├── .gitignore
├── CLAUDE.md             # Claude Code 向け詳細仕様
├── sources.yaml          # 収集ソース設定
├── watch_accounts.yaml   # X ウォッチアカウント設定
└── scripts/
    ├── run_pipeline.py   # メイン実行スクリプト
    ├── collect.py        # PHASE 1: 情報収集
    ├── analyze.py        # PHASE 2: レポート生成
    ├── generate.py       # PHASE 3: 投稿案・記事生成
    ├── image_gen.py      # PHASE 4: 画像生成
    └── notion_save.py    # PHASE 5: Notion 保存
```

---

## コスト目安

| 項目 | 1回あたり | 月額（毎日実行） |
|------|----------|----------------|
| Grok API | ~$0.05 | ~$1.5 |
| Aurora 画像（3枚） | ~$0.20 | ~$6 |
| **合計** | **~$0.25** | **~$7.5** |

---

## コマンド一覧

```bash
# ドライラン（API 呼び出しなし）
python scripts/run_pipeline.py --dry-run

# 本番実行
python scripts/run_pipeline.py

# 特定フェーズのみ実行
python scripts/run_pipeline.py --phase 3

# 日付を指定して実行
python scripts/run_pipeline.py --date 2026-05-01
```

---

## ライセンス

MIT
