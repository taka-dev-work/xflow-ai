# xflow-ai — CLAUDE.md

**プロジェクト名**: `xflow-ai`
**概要**: GrokのX最新アルゴリズム理解を活かし、情報収集からX投稿下書き生成までを全自動化するパイプライン。

このファイルはClaude Codeが自律実行するためのフロー定義・ツール設定・制約ルールです。
パイプライン全体を毎日スケジュール実行し、Notionに投稿下書きを自動生成することが目的です。

---

## パイプライン概要

```
① 情報収集    → PDF・YouTube・URL収集 + Grokによるツイート取得 → NotebookLMへ格納
② 分析        → NotebookLM（notebooklm-py）でreport/mind-map生成
③ コンテンツ生成 → note記事 + Grok APIでX投稿案3案生成
④ 画像生成    → Nanobanana Pro APIで投稿案に合わせた画像生成
⑤ 下書き保存  → Notion MCPでデータベースに3案を保存
```

実行トリガー：毎日 AM 7:00（JST）にcronで自動起動

---

## ツール・API設定

```yaml
tools:
  notebooklm:
    install: pip install "notebooklm-py[browser]"
    skill_install: notebooklm skill install
    auth: Google OAuth（初回のみブラウザログイン）
    note: 非公式API。Google側の変更で突然動かなくなる可能性あり。エラー時はスキップして継続。

  grok_api:
    base_url: https://api.x.ai/v1
    model_collect: grok-4.1-fast-non-reasoning   # ツイート収集・要約（低コスト）
    model_generate: grok-4.1-fast-reasoning       # X投稿案生成（アルゴリズム最適化）
    env: XAI_API_KEY
    cost: $0.20/M input, $0.50/M output

  nanobanana_api:
    model: gemini-3-pro-image-preview
    base_url: https://generativelanguage.googleapis.com/v1beta
    env: GOOGLE_AI_API_KEY
    cost: $0.134/枚（2K）、$0.24/枚（4K）
    resolution: 1024x1024  # SNS最適サイズ

  notion_mcp:
    server: https://mcp.notion.com/mcp
    database_id: ${NOTION_DRAFT_DB_ID}
    env: NOTION_API_KEY

  gmail_mcp:
    server: https://gmailmcp.googleapis.com/mcp/v1
    env: GOOGLE_OAUTH_TOKEN
    purpose: Grokスケジュールタスクからのツイート受信ログ

  x_api:
    env: X_BEARER_TOKEN
    purpose: ツイート取得（無料枠：月1,500読み取り）
```

---

## フェーズ別実行仕様

### PHASE 1: 情報収集

<default_to_action>
以下のソースを並列で収集し、notebooklm-pyで指定のNotebookに格納する。
エラーが発生したソースはスキップし、他のソースの処理を継続する。
</default_to_action>

<use_parallel_tool_calls>
依存関係のない収集タスクはすべて並列実行する。
PDF・URL収集 と Grokツイート取得 は同時に実行してよい。
</use_parallel_tool_calls>

**1-A: 静的ソース収集（毎日更新リストから）**

```python
# sources.yaml に定義されたソースを読み込み、NotebookLMへ追加
# - YouTube動画URL → notebooklm source add <url>
# - PDF（ローカルまたはURL）→ notebooklm source add <path>
# - Webページ → notebooklm source add <url>
```

**1-B: Grokスケジュールタスク（ツイート収集）**

```python
# Grok API（grok-4.1-fast-non-reasoning）で特定アカウントのツイートを取得
# 対象アカウントリスト: watch_accounts.yaml に定義
# 取得件数: 直近24時間、各アカウント最大10件
# 取得後: Gmailに要約メールを送信（ログ用）
# 同時に: テキストとしてNotebookLMに追加

PROMPT = """
以下のXアカウントの直近24時間の投稿を取得・要約してください。
要約形式: アカウント名、投稿日時、本文（140字以内）、エンゲージメント概算
"""
```

**1-C: NotebookLMへの格納**

```bash
# notebooklm-pyで全ソースを指定ノートブックへ追加
notebooklm use <NOTEBOOK_ID>
notebooklm source add <各ソース>
```

---

### PHASE 2: NotebookLM分析

```bash
# reportとmind-mapを生成してローカルに保存
notebooklm generate report --wait > ./tmp/report.md
notebooklm generate mind-map --wait > ./tmp/mindmap.json

# 分析結果をClaude Codeが読み込む
# → PHASE 3に引き渡す
```

エラーハンドリング：
- NotebookLM APIが失敗した場合、収集済みのraw textを直接PHASE 3に渡す
- タイムアウト: 120秒。超過した場合はスキップしてPHASE 3へ

---

### PHASE 3: コンテンツ生成

**3-A: X投稿案生成（Grok API）**

```python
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

USER_PROMPT = f"""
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
```

**3-B: note記事生成**

```python
# note AI generator Skillを使用して記事を生成
# 分析レポートから1,500〜2,000字の記事を作成
# 保存先: ./tmp/note_article.md
```

---

### PHASE 4: 画像生成（Nanobanana Pro API）

```python
# 投稿案3案それぞれに対応する画像を生成
# PHASE 3のGrok出力から image_prompt を自動生成してから実行

IMAGE_PROMPT_TEMPLATE = """
Xのソーシャルメディア投稿用のサムネイル画像を生成してください。
スタイル: モダン、ミニマル、日本語テキストを含む
テーマ: {post_theme}
テキスト: {hook_text}
アスペクト比: 1:1（1024x1024）
背景: グラデーションまたはダークテーマ
"""

# API呼び出し（3案分、並列実行）
# 保存先: ./tmp/images/post_A.png, post_B.png, post_C.png
```

コスト制御：
- 1日3枚固定（$0.402/日、月約$12）
- 生成失敗時はリトライ1回のみ。失敗した場合は画像なしでPhase 5へ

---

### PHASE 5: Notion下書き保存

Notionデータベース設計：

| プロパティ | 型 | 値の例 |
|---|---|---|
| タイトル | Title | 2026-04-26 投稿案A（拡散用） |
| ステータス | Select | 下書き / 承認済み / 投稿済み |
| 投稿タイプ | Select | 拡散用 / 保存用 / エンゲージメント用 |
| 本文 | Text | 投稿テキスト全文 |
| ハッシュタグ | Multi-select | AI, EC自動化, Shopify |
| 画像パス | Files | ./tmp/images/post_A.png |
| 生成日 | Date | 2026-04-26 |
| ソースレポート | URL | ./tmp/report.md |
| note記事 | URL | ./tmp/note_article.md |

```python
# Notion MCPで3案を一括登録
# MCPサーバー: https://mcp.notion.com/mcp
# 操作: notion-create-pages（3ページ作成）

for post in posts:  # 3案ループ
    notion_mcp.create_page(
        database_id=NOTION_DRAFT_DB_ID,
        properties={...}
    )
```

---

## 実行ルール・安全制約

<do_not_act_before_instructions>
以下の操作は自動実行してはいけない。必ず人間の確認を取ること：
- X APIへの直接投稿（ツイートの送信）
- NotebookLMのノートブック削除
- Notionのデータベース構造の変更
- APIキーの再生成・ローテーション
</do_not_act_before_instructions>

<minimal_implementation>
各フェーズで指定されたタスクのみ実行する。
追加機能の実装・リファクタリングは指示なしに行わない。
</minimal_implementation>

<error_handling>
- 各フェーズのエラーはログに記録し、次フェーズへ継続する
- 全フェーズ完了後にエラーサマリーをNotion「実行ログ」DBに書き込む
- APIコストが1日$5を超えた場合は即座に停止してアラートを送る
</error_handling>

---

## コスト管理

```yaml
daily_budget:
  grok_collect: ~$0.01
  grok_generate: ~$0.02
  nanobanana: ~$0.40
  total_daily: ~$0.43

monthly_estimate:
  api_costs: ~$13
  claude_pro: $20
  total: ~$33/月（約4,700円）
```

月次でコストレポートをNotionの「コスト管理」ページに自動更新する。

---

## ファイル構成

```
xflow-ai/
├── CLAUDE.md              # このファイル
├── .env                   # APIキー（gitignore必須）
├── sources.yaml           # 情報収集ソースリスト
├── watch_accounts.yaml    # Xウォッチアカウントリスト
├── scripts/
│   ├── run_pipeline.py    # メインパイプライン実行スクリプト
│   ├── collect.py         # PHASE 1: 情報収集
│   ├── analyze.py         # PHASE 2: NotebookLM分析
│   ├── generate.py        # PHASE 3: コンテンツ生成
│   ├── image_gen.py       # PHASE 4: 画像生成
│   └── notion_save.py     # PHASE 5: Notion保存
├── tmp/                   # 一時ファイル（gitignore）
│   ├── report.md
│   ├── mindmap.json
│   ├── note_article.md
│   └── images/
└── logs/                  # 実行ログ（gitignore）
```

---

## 初回セットアップ手順

```bash
# 1. 依存関係インストール
pip install "notebooklm-py[browser]" anthropic openai requests notion-client

# 2. notebooklm-py スキルをClaude Codeにインストール
notebooklm skill install
# または
npx skills add teng-lin/notebooklm-py

# 3. NotebookLMにログイン（初回のみ）
notebooklm login

# 4. 対象ノートブックを作成して設定
notebooklm create "X投稿自動化ソース"
# → 表示されたNOTEBOOK_IDを .env に記載

# 5. .env を設定
cp .env.example .env
# XAI_API_KEY, GOOGLE_AI_API_KEY, NOTION_API_KEY,
# NOTION_DRAFT_DB_ID, X_BEARER_TOKEN を記入

# 6. cronに登録（毎日AM 7:00 JST）
crontab -e
# 0 22 * * * cd /path/to/project && python scripts/run_pipeline.py
# ※ UTC 22:00 = JST 07:00

# 7. 動作確認（ドライラン）
python scripts/run_pipeline.py --dry-run
```

---

## 参考リンク

- notebooklm-py: https://github.com/teng-lin/notebooklm-py
- Grok API docs: https://docs.x.ai/developers/models
- Nanobanana Pro API: https://ai.google.dev/gemini-api/docs/image-generation
- Notion MCP: https://mcp.notion.com/mcp
