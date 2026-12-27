# 一般AIアプリ向け導入＆ビルドガイド（Meta Muse / Gemini / ChatGPT / Claude.ai）

`zeta-Chorus`（スキル名：`zeta-chorus`）は、`skills/zeta-chorus/` を唯一の正本（Single Source of Truth）として、以下の **4種類の配布パッケージ** を提供しています。

---

## 1. 配布パッケージの入手方法

### 方法A：GitHub Releases から直接ダウンロード（コマンド不要・おすすめ）
[GitHub Releases（最新版）](https://github.com/notKna/zeta-Chorus/releases/latest) の **Assets** から、お使いのアプリに対応するファイルをそのままダウンロードできます。

| ターゲット | 配布ファイル | 対象アプリ | 特徴 |
| :--- | :--- | :--- | :--- |
| `lite` | `zeta-chorus-lite.md` | **その他一般チャット全般**（Grok 等） | 貼り付けるだけで使える代表8名圧縮・ワンショット版（約3,000文字） |
| `meta-muse` | `zeta-chorus-meta-muse.zip` | **Meta Muse** | 並列サブエージェント対応・全22名個別ファイル構成・ライト（3名）モード＆Spaces活用ガイド付き |
| `gemini-claude` | `zeta-chorus-gemini-claude.zip` | **Gemini Skills** / **Claude.ai Skills** | `SKILL.md`＋1階層フラットな4参照ファイル構成・単一チャット向け3フェーズ分離プロトコル採用 |
| `chatgpt-projects` | `zeta-chorus-chatgpt-projects.zip` | **ChatGPT Projects** | 指示文（8,000字上限対応）＋4ファイル構成（Free プランの上限5ファイル以内） |

### 方法B：手元で自動ビルドする場合（Python 3 標準ライブラリのみ・追加依存なし）
```bash
# 全4パッケージを dist/ に一括生成
python3 scripts/build_dist.py

# 特定のターゲットのみ生成する場合
python3 scripts/build_dist.py --targets meta-muse gemini-claude
```

---

## 2. アプリ別の導入手順

### その他チャットAI（ワンショット・ライト版：いちばん手軽）
- `zeta-chorus-lite.md` の全文をコピーし、末尾にプロット原稿またはスクショを添えて任意のチャットAIへ送信するだけで簡易3名評価を実行できます。

### Meta Muse
1. `zeta-chorus-meta-muse.zip` を Meta Muse のチャットへ添付し、次のように指示します。
   ```text
   添付した ZIP ファイルを展開して、中の `zeta-chorus` フォルダ一式を `~/workspace/skills/zeta-chorus/` に配置してください。
   今後、私から「zeta-ai のプロットを評価して」「zeta-chorus でレビューして」と頼まれたときは、必ず `~/workspace/skills/zeta-chorus/SKILL.md` を開いて全文を読み、手順に従って実行するよう記憶してください。
   ```
2. 導入後は「`zeta-chorus` でこのプロットを評価してください（無料枠節約なら『ライトモード（3名）で』）」とスクショや原稿を渡します。

### Gemini（Gemini Skills）
1. [gemini.google.com](https://gemini.google.com/)（または Mac アプリ）を開き、サイドバーの **カスタマイズ > スキル**（Customize > Skills）へ進みます。
2. **作成 > アップロード** を選び、`zeta-chorus-gemini-claude.zip` をそのままアップロードします。
3. チャットで `/zeta-chorus` と呼び出すか、プロット原稿・スクショを貼って評価を依頼します（無料プランでは3名ライトモード推奨）。

### Claude.ai（Claude Skills）
1. Claude.ai（または Claude Desktop）の **Customize > Skills**（または Settings > Capabilities > Skills）を開きます。
2. **Create skill > Upload a skill** から `zeta-chorus-gemini-claude.zip` をアップロードし、スイッチを有効化します。

### ChatGPT（ChatGPT Projects）
1. `zeta-chorus-chatgpt-projects.zip` を展開します。
2. ChatGPT で新しい **Project（プロジェクト）** を作成します（例：`zeta-Chorus`）。
3. **Instructions（指示）** に `PROJECT_INSTRUCTIONS.md` の全文を貼り付けて保存します。
4. **Files（ファイル）** に以下の4ファイルだけをアップロードします（Free プランの上限5ファイルに対して1枠余裕があります）。
   - `01_rubric_and_format.md`
   - `02_selection_and_group_AB.md`
   - `03_personas_group_CD.md`
   - `04_personas_group_E.md`

---

## 3. 単一チャット環境での精度を保つ設計（3フェーズ分離）

並列サブエージェントを持たない Gemini / ChatGPT / Claude.ai 版では、1人目のエピソード評を見てから2人目の一覧0.8秒判定をしてしまう「ネタバレ汚染」や「先行評価への同調バイアス」を防ぐため、以下の順で実行する設計になっています。

1. **Phase A（一覧0.8秒スキャン一括確定）**：本文評価に入る前に、選抜全員分の段階1タップ判定と初期期待だけを先に確定（後出し変更禁止）。
2. **Phase B（個別〜初手の独立再演）**：1名ずつ先行者の点数・感想を遮断し、固有の閲覧癖・口調で段階2〜5を再演。
3. **Phase C（2値スコア集計＆6章レポート）**：`実効スコア = round(開封後スコア × 一覧突破係数)` を算出して6章レポートを出力（5〜6名実行時は2ターン分割も可）。
