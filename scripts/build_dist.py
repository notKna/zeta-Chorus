#!/usr/bin/env python3
"""Build distribution packages for general AI apps from skills/zeta-chorus/.

Single Source of Truth:
    skills/zeta-chorus/

Generated targets (under --out-dir, default: dist/):
    1. meta-muse        -> dist/zeta-chorus-meta-muse.zip
    2. gemini-claude    -> dist/zeta-chorus-gemini-claude.zip
    3. chatgpt-projects -> dist/zeta-chorus-chatgpt-projects.zip
    4. lite             -> dist/zeta-chorus-lite.md (and dist/lite/LITE_PROMPT.md)

Usage:
    python3 scripts/build_dist.py
    python3 scripts/build_dist.py --targets meta-muse gemini-claude
    python3 scripts/build_dist.py --out-dir ./dist
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_SRC = REPO_ROOT / "skills" / "zeta-chorus"
EXAMPLES_SRC = REPO_ROOT / "examples"

ALL_TARGETS = ("meta-muse", "gemini-claude", "chatgpt-projects", "lite")

GROUP_AB_IDS = [f"P{i:02d}" for i in range(1, 9)]
GROUP_CD_IDS = [f"P{i:02d}" for i in range(9, 17)]
GROUP_E_IDS = [f"P{i:02d}" for i in range(17, 23)]
LITE_CORE_IDS = ("P01", "P02", "P05", "P09", "P13", "P14", "P16", "P17")

GEMINI_DESCRIPTION_LIMIT = 1024
CHATGPT_INSTRUCTIONS_LIMIT = 8000


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def zip_directory(src_dir: Path, zip_path: Path, root_name: str | None = None) -> None:
    """Create a deterministic ZIP archive from src_dir."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()

    base_name = root_name or src_dir.name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_dir():
                continue
            rel = file_path.relative_to(src_dir)
            arcname = str(Path(base_name) / rel)
            info = zipfile.ZipInfo(arcname)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.date_time = (2026, 1, 1, 0, 0, 0)
            zf.writestr(info, file_path.read_bytes())


def load_personas() -> dict[str, str]:
    personas_dir = SKILL_SRC / "references" / "personas"
    personas: dict[str, str] = {}
    for i in range(1, 23):
        pid = f"P{i:02d}"
        pfile = personas_dir / f"{pid}.md"
        if not pfile.exists():
            raise FileNotFoundError(f"Missing persona file: {pfile}")
        personas[pid] = read_text(pfile).strip()
    return personas


def extract_frontmatter_description(skill_md: str) -> str:
    m = re.search(r"^description:\s*(.+)$", skill_md, flags=re.MULTILINE)
    if not m:
        raise ValueError("Frontmatter description not found in SKILL.md")
    return m.group(1).strip()


# ---------------------------------------------------------------------------
# Shared deduplicated reference builders (for Gemini / Claude / ChatGPT)
# ---------------------------------------------------------------------------

def build_rubric_and_format() -> str:
    """Combine funnel_and_consistency.md with compact output format (no duplication)."""
    rubric = read_text(SKILL_SRC / "references" / "funnel_and_consistency.md").strip()

    compact_format = """
---

## 7. ペルソナ別シミュレーション出力フォーマット（単一チャット用・コンパクト版）

各ペルソナのシミュレーション時は、以下の厳守ルールと出力フォーマットに従うこと。

### 実行時の厳守ルール
- **口調・憑依優先**：AIの丁寧な定型口調を排し、割り当てペルソナの一人称・口調・感情・閲覧癖に完全に憑依する。
- **独立判定の徹底**：先行ペルソナの点数・感想・結論に引きずられず、必ずこの人物の嗜好と閲覧行動だけで判定する。
- **閲覧癖の忠実再現**：「冒頭3行だけ読む」「キャラ画像とセリフだけ見て即押し」等のタイプは、本当に後半を読まずにエピソード画面へ進んだ前提で評価する。
- **辛口・重厚層のメタ試し打ち禁止**：`P16` や `P03`・`P04` 等の精読・辛口層は、AI応答テスト目的だけで試し打ち送信させないこと。
- **Phase A の固定**：段階1（一覧0.8秒スキャン）のタップ判定は、個別ページ・エピソード本文を評価する前に全員分まとめて確定させ、後出しで書き換えないこと。

### 各ペルソナの出力項目（1名あたり400〜650字目安）
1. **一覧判定（Phase A で先に確定）**：
   - タップ判定（`即タップ` / `少し迷ってタップ` / `本来は流し見スルー` / `完全スルー`）
   - 0.8秒で指が止まった／素通りした理由と、この時点で抱いた初期期待（1〜2文）
2. **個別ページ閲覧ログ**：
   - どこまで読み・どこを飛ばしたか／「トークを始める」押下判定（`押した` / `迷いつつ押した` / `本来なら閉じた`）と理由
3. **トークプロフィール**：
   - 選択行動（`自前汎用プロフ` / `既定プロフ` / `一部改変` / `迷って面倒になった`）と干渉・加点コメント（※既定プロフ不在のみでの減点禁止）
4. **エピソード体験＆一貫性**：
   - 導入の型（ダイレクトパス／キャラクリ／自由割り込み）、分量と熱量の釣り合い、全体の一貫性（`完全一致・期待以上` / `概ね一致` / `軽微なズレあり` / `重大な断絶・期待外れ` ※予告されたギャップと裏切りを区別）
5. **最終判定＆最初の1メッセージ実演**：
   - 開封後スコア（`XX%`・6段階アンカー厳守）／到達ステータス
   - 最大の推進力（1行）／最大のブレーキ（1行）
   - 入力欄シミュレーション（送信する場合は実際に打つ1通目の全文、離脱する場合は入力欄での脳内独白）
"""
    return rubric + "\n" + compact_format.strip()


def adapt_selection_matrix_for_flat_files() -> str:
    """Adapt persona_selection_matrix.md links from ./personas/PXX.md to 4-file references."""
    raw = read_text(SKILL_SRC / "references" / "persona_selection_matrix.md")

    # Update intro note
    raw = raw.replace(
        "選ばれたペルソナの個別定義ファイル（`./personas/P01.md` 〜 `./personas/P22.md`）だけを読み込んで並列サブエージェントへ割り当てる。",
        "選ばれたペルソナの個別定義を、本ファイル後半（Group A・B）および `03_personas_group_CD.md`（Group C・D）・`04_personas_group_E.md`（Group E）から参照して評価を実行する。",
    )

    # Replace individual file links in table with target bundle file names
    def repl_link(match: re.Match[str]) -> str:
        pid = match.group(1)
        num = int(pid[1:])
        if 1 <= num <= 8:
            return f"本ファイル内 `#{pid}`"
        if 9 <= num <= 16:
            return f"`03_personas_group_CD.md` (`{pid}`)"
        return f"`04_personas_group_E.md` (`{pid}`)"

    raw = re.sub(r"\[(P\d{2})\.md\]\(\./personas/P\d{2}\.md\)", repl_link, raw)
    return raw.strip()


def merge_personas_section(title: str, ids: list[str], personas: dict[str, str]) -> str:
    blocks = [f"# {title}\n"]
    for pid in ids:
        # Demote # PXX to ## PXX so document hierarchy stays clean
        body = re.sub(r"^# ", "## ", personas[pid], count=1)
        blocks.append(body)
        blocks.append("\n---\n")
    return "\n".join(blocks).rstrip("-\n")


def build_flat_reference_files(personas: dict[str, str]) -> dict[str, str]:
    """Build the 4 flat reference files shared by Gemini/Claude and ChatGPT Projects."""
    file1 = build_rubric_and_format()

    matrix = adapt_selection_matrix_for_flat_files()
    group_ab = merge_personas_section(
        "個別ペルソナ定義：Group A・B（P01〜P08）", GROUP_AB_IDS, personas
    )
    file2 = matrix + "\n\n---\n\n" + group_ab

    file3 = merge_personas_section(
        "個別ペルソナ定義：Group C・D（P09〜P16）", GROUP_CD_IDS, personas
    )
    file4 = merge_personas_section(
        "個別ペルソナ定義：Group E（P17〜P22）", GROUP_E_IDS, personas
    )

    return {
        "01_rubric_and_format.md": file1,
        "02_selection_and_group_AB.md": file2,
        "03_personas_group_CD.md": file3,
        "04_personas_group_E.md": file4,
    }


# ---------------------------------------------------------------------------
# Target 1: Meta Muse
# ---------------------------------------------------------------------------

def build_meta_muse_skill_md() -> str:
    return """---
name: zeta-chorus
description: Evaluate zeta-ai story chat plots (titles, thumbnails, taglines, introductions, character lists, default user profiles, and opening episodes) using parallel persona subagents in Meta Muse to diagnose funnel drop-off, experience consistency, and first-message conversion intent. Use whenever the user asks to review, critique, test, compare, or improve a zeta-ai plot or story chat draft (zeta-aiのプロット評価・レビュー・診断・改善・比較・初手送信率テスト).
---
# zeta-chorus（Meta Muse 版：zeta-ai プロット多ペルソナ評価スキル）

zeta-ai（AIストーリーチャットサービス）のプロット原稿やスクリーンショットに対し、深掘りされた複数のペルソナ別サブエージェントを並列起動して、**「動線1〜4を経て最終的に最初の一メッセージを送ってみたくなるか（初手のキャッチ力／初手送信意欲）」**と**「入口から初手までの体験の一貫性」**を診断・改善提案するスキルである。

長期的な継続率やトーク総量・ランキング順位の予測ではなく、実際のモバイル導線上での「指の止まり方・読み飛ばされ方・期待の一貫性・初手を打ちたくなる起動力」に徹して診断することを目的とする。

---

## Meta Muse での必須運用ルール（実行前に必ず確認）

1. **起動宣言の明示（可視化）**：
   - 本スキルを実行する際は、処理開始時またはレポート冒頭に必ず以下を明記すること。
   - `【zeta-chorus（Meta Muse版）起動】実行方式：並列サブエージェント（またはフェーズ分離フォールバック）｜モード：標準（5〜6名）／ライト（3名）／指定（N名）`
2. **参照ファイルの必ず直接読み込み（記憶補完の禁止）**：
   - 以下の参照ファイルは、過去の要約や記憶だけで済ませず、**必ずファイル読み込みツールで実際に開いて内容を確認する**こと（ペルソナ定義は選抜後に該当分のみ開く）。
   - 評価基準・zeta仕組み前提知識・重み付け・一貫性定義：`./references/funnel_and_consistency.md`
   - 全22名クイック一覧＆4枠選抜マトリクス：`./references/persona_selection_matrix.md`
   - サブエージェント投入用プロンプト雛形：`./references/subagent_prompt_template.md`
   - 個別ペルソナ定義（選抜したペルソナ分のみ開く）：`./references/personas/P01.md` 〜 `./references/personas/P22.md`
3. **安全性・ローカル完結**：
   - 本スキルは外部サイトへの通信・送信・認証操作を一切行わない。ユーザーがチャットで渡したプロット素材（テキスト・添付画像）と本スキル配下の Markdown ファイルのみを使って評価を完結させること。

---

## 実行ワークフロー（Step 1〜Step 4）

### Step 1：入力の整理・一覧切り詰め生成・ブラインド前処理

1. ユーザーから渡された素材（一覧・個別ページ・キャラクター・トークプロフィール・エピソードのスクリーンショットや添付画像、テキスト原稿、または両者の併用）を動線1〜4に整理する。
   - 紹介文やエピソード内の挿絵・画像、キャラクター画像、トークプロフィールに添付された画像もそのまま該当動線の評価素材として扱う。
   - 一部情報が欠けていても止まらず進めること（例：既定トークプロフィールの記載・画像がなければ「既定プロフィールなし／未指定」として扱う）。
   - ただし**エピソード（デフォルトイントロ）本文もタイトル・紹介文も欠けていて評価そのものが成立しない場合のみ**、不足情報を簡潔にユーザーへ確認する。
2. **疑似一覧切り詰めタイトルの自動生成**：
   - 一覧画面のスクリーンショットがない場合、全文タイトルの先頭9〜11文字前後で切った表示文字列（例：`深夜の古書店と謎の...`）を作成し、サブエージェントの一覧判定用パケットへ必ず入れる。
3. **ブラインド前処理（ハロー効果の防止）**：
   - 入力テキストにトーク数（例：`数十万`・`数十`）、いいね数、保存数、コメント数、ランキング順位・「人気作／伸びていない作」といった実績ラベルが含まれる場合、**サブエージェントへ渡すテキストパケットからはこれらを完全に除去する**。
   - スクリーンショット画像に数値やバッジが写り込んでいる場合は、雛形にある「実績メタ情報の無視ルール」を適用する。
4. **添付画像の確認と受け渡し準備**：
   - ユーザーが添付した画像のVM内ファイルパスを確認する。サブエージェント側で画像ファイルへ直接アクセスできる場合はパスをそのまま渡す。
   - 万が一サブエージェント側で画像ファイルを参照できない場合は、親エージェントが先に画像を目視確認し、**実績メタ数値（トーク数・順位等）を一切含めない客観的なビジュアル描写（絵柄・構図・色味・表情・文字配置・見切れ具合等）**を書き起こしてプロットパケットへ補完する。

---

### Step 2：ペルソナの選抜と個別定義の読み込み

1. `./references/persona_selection_matrix.md` を**必ず開いて確認**し、ユーザー指定または実行モードに応じてペルソナを選抜する。
   - **標準モード（既定：5〜6名、基本5名）**：パネルが「そのジャンルを許容できる身内」だけで固まり上振れするのを防ぐため、以下の4枠バランスで編成する（間口が広い・複数軸のプレイスタイル摩擦を同時に見たい場合は摩擦枠を2名にして6名にする）。
     - **本命ターゲット枠（既定2名）**：想定ジャンル・対象性別・体験に最も近い層（キャラクリ志向なら `P17`、箱庭観測志向なら `P18`/`P19`、非日常夢なら `P22` も積極的に活用）
     - **行動摩擦・プレイスタイル検証枠（既定1〜2名）**：飛ばし読み即押し層（`P13`・`P05`）、直感試し打ち層（`P20`・`P21`）、受け身初心者（`P14`）、自由RP・観測層（`P09`・`P03`・`P18`・`P19`）など
     - **隣接・非本命（ミスマッチ境界）枠（既定1名）**：サムネや絵柄で誤認流入し得るが求める糖度・温度感がズレている層、またはおすすめ欄を流し見する別ジャンルの一般ライト層
     - **一貫性・辛口比較枠（既定1名）**：温度差・キャラブレ・市場での看板競争力に厳しい層（`P16`・`P07`・`P11`・`P15` 等）
   - **ライトモード（3名：トークン節約・初回お試し向け）**：ユーザーから「ライトで」「3名で」「軽めに」「手早く」等の指定があった場合は、**本命ターゲット枠1名 ＋ 行動摩擦枠1名 ＋ 隣接非本命または一貫性辛口枠1名**の計3名を選抜する。
   - **ユーザー指定優先**：人数や特定ペルソナID（例：`P01`, `P14`, `P16`）の明示指定がある場合は必ずそちらを優先する。
2. 選抜したペルソナに対応する個別定義ファイル（`./references/personas/PXX.md`）**のみ**を実際に開いて全文を読み込む（未選抜ペルソナのファイルは読まないことでコンテキストとトークン消費を抑える）。

※ 選抜したペルソナ名・ID・枠の割り当て理由をユーザーへの最終レポート冒頭で簡潔に明示すること。

---

### Step 3：並列サブエージェントの一気通貫シミュレーション

1. `./references/subagent_prompt_template.md` を**必ず開いて確認**し、各ペルソナの定義全文（`./references/personas/PXX.md` の内容）と整理済みプロットパケットをプレースホルダーへ漏れなく埋め込む。
2. 添付画像がある場合は、該当する `{{..._IMAGE(S)_OR_NONE}}` にVM上の画像パス（および必要に応じ客観ビジュアル描写）を記載する。
3. **【優先方式】Meta Muse の並列サブエージェント機能で同時起動する**：
   - 選抜した全員を、**互いに他者の出力を見ない独立コンテキストのサブエージェント**として並列起動し、1パスで動線1→4と「最初の1メッセージ実演」まで完走させる。
   - 親エージェント側の事前予測・感想・他ペルソナの意見はサブエージェントのプロンプトへ一切混入させないこと。
   - 全サブエージェントの完了結果が揃ってから Step 4 へ進む。
4. **【フォールバック方式】並列サブエージェントが起動できない／制限された場合**：
   - もしツール制約・クォータ・エラー等により並列サブエージェントを起動できない場合は、単一コンテキストでのネタバレ汚染と同調バイアスを最小化するため、以下の**3フェーズ分離プロトコル**に切り替えて実行し、レポート冒頭にフォールバック実行である旨を明記する。
     - **Phase A（一覧0.8秒スキャン一括確定）**：個別ページやエピソード本文の判定へ進む前に、選抜全員分の「段階1：タップ判定・理由・初期期待」だけを先にまとめて確定させる。
     - **Phase B（個別〜初手の独立再演）**：各ペルソナを1名ずつ処理し、各人の評価開始時に「先行ペルソナの点数・感想を遮断し、この人物の閲覧癖と価値観のみで独立判定する」前提を徹底して段階2〜5を出力する。
     - **Phase C（集計）**：Phase A のタップ判定と Phase B の開封後スコアをそのまま Step 4 へ渡す（後出しで Phase A のタップ判定を書き換えない）。

---

### Step 4：横断分析・集約レポートの出力

全ペルソナの評価結果が揃ったら、各ペルソナの**「開封後スコア」**に対し、段階1の4段階タップ判定に応じた**一覧突破係数**を掛けて **`一覧突破込みの実効スコア`（`round(開封後スコア × 係数)`）** を正確に算出する。

- `即タップ（本命フック）`：係数 **`1.00`**
- `少し迷ってタップ（明確な引っかかりあり）`：係数 **`0.75`**
- `本来は流し見スルー（絵は良いが自分向けではない／看板の引き不足）`：係数 **`0.20`**
- `完全スルー（対象外・地雷気配）`：係数 **`0.05`**

※ 計算ミスを防ぐため、サマリー表の集計時は必要に応じて Python 等で検算してから数値を記載すること。

制作者がすぐ次の改善へ動ける以下の **6章構成** で集約レポートを作成する（チャット本文にはサマリーだけでなく、特に第5章の1通目原文と第6章の具体改稿案を省略せず提示すること）。

1. **ペルソナ別・到達＆2値スコアサマリー表**
   - 冒頭に起動宣言と選抜理由を簡潔に記載する。
   - 列：`ペルソナ（役割枠）` / `一覧タップ（係数）` / `個別閲覧深度` / `プロフ選択` / `一貫性` / `開封後スコア` / `実効スコア` / `到達ステータス`
   - 表の下に、**全体平均（開封後／実効）** に加えて **本命・摩擦層の平均** と **隣接非本命・辛口層の平均** を分けて併記する（3名ライトモード時は本命・摩擦2名と隣接/辛口1名の対比を併記）。
2. **ターゲット刺さり度・間口・未到達ロスの総評**
   - 「本命層には強く刺さるが間口が狭いニッチ良作」「中身は刺さるのに一覧看板で取りこぼしている未到達ロス（`開封後 ≧ 65%` かつ段階1スルー）」「一覧で惹きながら中身で裏切る看板詐欺（`即タップ` かつ `開封後 ≦ 40%`）」「本命層すら冷める迷いで離脱する構造欠陥」を切り分ける。
3. **体験の一貫性（期待値ギャップ）診断**
   - 一覧（先頭10字・サムネ・一言）で抱かせた初期期待と、個別ページのキャラ像・エピソードの実態が噛み合っていたかを診断する。「予告されたギャップ（快感）」と「予告なき裏切り（減点）」を明確に区別する。
4. **ファネル別の歩留まり・加点減点ポイント**
   - ① 発見・一覧フック（競合20枚前提での停止力、0.8秒での先頭9〜11文字判読性、サムネ視認性）
   - ② 個別ページ（読み飛ばし耐性、冒頭3行の強さ、キャラ紹介の魅力 ※プラグイン数や内部プロンプト推測は評価から切り離す）
   - ③ トークプロフィール（※低重み・加点型。自前汎用プロフ持ち込み時の干渉有無と、既定プロフのボーナス効果のみ記載）
   - ④ エピソード＆初手ハードル（導入の型＝ダイレクトパス／キャラクリ入力／自由割り込み、熱量に見合う分量と「ワクワクする迷い vs 冷める迷い」、「本気の好感触（70%以上）」と「様子見試し打ち（55〜69%）」の別、主人公乗っ取りの有無）
   - ※ 軽微な誤植・表記揺れが見つかった場合は、スコアへの過剰な影響を避けつつ、作者向けの補足メモとして簡潔に拾い上げる。
5. **各ペルソナが打ち込んだ「最初の1メッセージ」比較**
   - 送信したペルソナの1通目（雑な試し打ちやキャラクリ入力も含む）を原文比較し、狙った通りの会話が立ち上がるかを確認する。離脱・フリーズしたペルソナについては「入力欄のどの瞬間に冷める迷いが起きたか」を対比する。
6. **初手送信率を高める改善アクション（優先度順・具体改稿案付き）**
   - 優先度（高／中／低）ごとに、そのまま貼り替えて試せる具体案（タイトル先頭10文字の組み替え案、紹介文冒頭3行の並び替え案、エピソードの削り箇所・導入改善案、任意加点としての既定プロフ案など）を提示する。

### レポート保存オプション（Meta Muse 活用）

- レポートは必ずチャット上で完結して閲覧できる形で提示する。
- ユーザーから「レポートを保存して」「過去作と比較したい」「Space に記録して」等の要望があった場合は、VM内の `~/workspace/zeta-reviews/YYYYMMDD_<プロット短縮名>.md` へ Markdown ファイルとして保存し（各ペルソナの生ログも末尾に付録として残すと検証に役立つ）、保存先を案内する。
"""


def build_meta_muse_subagent_template() -> str:
    base = read_text(SKILL_SRC / "references" / "subagent_prompt_template.md")
    base = base.replace(
        "# 並列サブエージェント用プロンプト雛形（一気通貫シミュレーション）",
        "# 並列サブエージェント用プロンプト雛形（Meta Muse 版・一気通貫シミュレーション）",
        1,
    )
    base = base.replace(
        "※ 添付画像パスが記載されている場合、該当段階の判定を行う前に必ず画像閲覧機能で目視確認してください。",
        "※ 添付画像パスが記載されている場合、該当段階の判定を行う前に必ず画像閲覧機能で目視確認してください。もし画像ファイルへ直接アクセスできない場合は、併記された「客観ビジュアル描写」をもとに判定してください（存在しない描写を捏造しないこと）。",
        1,
    )
    base = base.replace(
        "## 親エージェントによる画像受け渡し時の補足",
        "## 親エージェントによる画像受け渡し時の補足（Meta Muse VM 向け）",
        1,
    )
    extra_bullet = (
        "- サブエージェントが画像ファイルへ直接アクセスできない環境・制約が発生した場合に限り、"
        "親エージェントが事前に画像を目視し、**トーク数・いいね数・ランキング順位などの実績メタ情報を完全に除外した客観的なビジュアル描写**"
        "（構図・絵柄・視認性・文字の見切れ等）を作成して同じ欄へ併記する。\n"
    )
    base = base.replace(
        "- 画像のみで構成される入力、テキスト原稿のみの入力",
        extra_bullet + "- 画像のみで構成される入力、テキスト原稿のみの入力",
        1,
    )
    return base.strip()


def build_meta_muse_readme() -> str:
    return """# zeta-chorus（Meta Muse 版）導入＆使い方ガイド

このパッケージは、**zeta-ai プロット多ペルソナ評価スキル（`zeta-chorus`）** を **Meta Muse** の専用VM・並列サブエージェント環境で動かせるように最適化した配布版です。

## 1. 同梱ファイルと安全性

- `README_MUSE.md`：本ガイド
- `input_template.md`：テキスト原稿整理用の入力テンプレート
- `sample_plot.md`：動作確認用の架空サンプルプロット
- `zeta-chorus/`：Meta Muse の VM に配置するスキル本体（`SKILL.md`＋参照ファイル＋全22ペルソナ定義）

本パッケージは **純粋な Markdown 文書のみ** で構成されており、実行スクリプト・外部URL送信指示・認証情報の要求は一切含んでいません。

## 2. Meta Muse への導入手順（初回のみ）

`zeta-chorus-meta-muse.zip` を Meta Muse のチャットへ添付し、次のメッセージを送ってください。

```text
添付した ZIP ファイルを展開して、中の `zeta-chorus` フォルダ一式を `~/workspace/skills/zeta-chorus/` に配置してください。
今後、私から「zeta-ai のプロットを評価して」「zeta-chorus でレビューして」と頼まれたときは、必ず `~/workspace/skills/zeta-chorus/SKILL.md` を開いて全文を読み、手順に従って実行するよう記憶してください。
配置が完了したら、フォルダ内のファイル構成を確認して報告してください。
```

## 3. 使い方

- **標準モード（5〜6名・既定）**：
  `zeta-chorus を使って、この zeta-ai プロットを評価してください。`（スクショ添付またはテキスト貼り付け）
- **ライトモード（3名・無料枠のトークン節約向け）**：
  `zeta-chorus のライトモード（3名）で、この zeta-ai プロットを評価してください。`
- **ペルソナ指定**：
  `zeta-chorus で、P01・P13・P14・P16・P20 を指定して評価してください。`

## 4. Meta Muse ならではの活用（任意）

- **履歴保存**：依頼に「`~/workspace/zeta-reviews/` に Markdown 保存して」と添えると履歴を残せます。
- **Spaces で比較ボード化**：「`~/workspace/zeta-reviews/` の評価レポートを一覧比較できる Space を作って」と依頼すると、作品別の開封後／実効スコアや未到達ロスを比較できる専用画面を作れます。
"""


def build_target_meta_muse(out_dir: Path) -> Path:
    stage = out_dir / "meta-muse"
    if stage.exists():
        shutil.rmtree(stage)

    skill_out = stage / "zeta-chorus"
    refs_out = skill_out / "references"
    personas_out = refs_out / "personas"
    personas_out.mkdir(parents=True, exist_ok=True)

    write_text(skill_out / "SKILL.md", build_meta_muse_skill_md())
    shutil.copy2(SKILL_SRC / "references" / "funnel_and_consistency.md", refs_out / "funnel_and_consistency.md")
    shutil.copy2(SKILL_SRC / "references" / "persona_selection_matrix.md", refs_out / "persona_selection_matrix.md")
    write_text(refs_out / "subagent_prompt_template.md", build_meta_muse_subagent_template())

    for pfile in sorted((SKILL_SRC / "references" / "personas").glob("P*.md")):
        shutil.copy2(pfile, personas_out / pfile.name)

    write_text(stage / "README_MUSE.md", build_meta_muse_readme())
    shutil.copy2(EXAMPLES_SRC / "input_template.md", stage / "input_template.md")
    shutil.copy2(EXAMPLES_SRC / "sample_plot.md", stage / "sample_plot.md")

    zip_path = out_dir / "zeta-chorus-meta-muse.zip"
    zip_directory(stage, zip_path, root_name="zeta-chorus-meta-muse")
    return zip_path


# ---------------------------------------------------------------------------
# Target 2: Gemini Skills & Claude.ai Skills (1-level flat ZIP)
# ---------------------------------------------------------------------------

def build_gemini_claude_skill_md() -> str:
    return """---
name: zeta-chorus
description: Evaluate zeta-ai story chat plots (titles, thumbnails, taglines, introductions, character lists, default profiles, opening episodes) using multi-persona phase-separated simulation to diagnose funnel drop-off, experience consistency, and first-message conversion intent (zeta-aiのプロット評価・レビュー・診断・改善・初手送信率テスト).
---
# zeta-chorus（Gemini Skills / Claude.ai 版）

zeta-ai（AIストーリーチャットサービス）のプロット原稿やスクリーンショットに対し、複数のペルソナ視点から**「動線1〜4を経て最終的に最初の一メッセージを送ってみたくなるか（初手のキャッチ力）」**と**「入口から初手までの体験の一貫性」**を診断・改善提案するスキルである。

単一チャット環境（並列サブエージェントなし）でも同調バイアスやネタバレ汚染を起こさぬよう、**3フェーズ分離プロトコル**で実行する。

## 参照ファイル（すべて同階層の `references/` 配下）

- 評価基準・2値スコア定義・出力フォーマット：`./references/01_rubric_and_format.md`
- 全22名選抜マトリクス＆Group A・B（`P01`〜`P08`）：`./references/02_selection_and_group_AB.md`
- 個別ペルソナ定義 Group C・D（`P09`〜`P16`）：`./references/03_personas_group_CD.md`
- 個別ペルソナ定義 Group E（`P17`〜`P22`）：`./references/04_personas_group_E.md`

---

## 実行ワークフロー

### Step 1：入力整理・一覧切り詰め・ブラインド前処理
1. 渡された素材（スクリーンショット画像、テキスト原稿、または併用）を動線1〜4に整理する。一部欠けていても止まらず進める（タイトル・紹介文・エピソード本文がすべて欠けている場合のみ不足を確認）。
2. 一覧スクショがない場合は、**全文タイトルの先頭9〜11文字前後で切った疑似一覧表示**（例：`深夜の古書店と謎の...`）を必ず作成する。
3. トーク数・いいね数・保存数・コメント数・ランキング順位・「人気作／伸びていない作」等の実績メタ情報は**完全に無視（ブラインド評価）**する。

### Step 2：モード決定とペルソナ選抜
`./references/02_selection_and_group_AB.md` の選抜マトリクスを参照し、以下から選抜する（ユーザーから人数や特定IDの指定がある場合はそれを優先）。
- **標準モード（5名・既定）**：本命ターゲット枠2名 ＋ 行動摩擦枠1名 ＋ 隣接・非本命枠1名 ＋ 一貫性・辛口枠1名（幅広に見たい場合は摩擦枠を2名にして6名）
- **ライトモード（3名・手早く1ターン完結向け）**：ユーザーから「ライトで」「3名で」「手早く」等の指定がある場合、または無料枠で軽快に回したい場合は **本命1名 ＋ 行動摩擦1名 ＋ 隣接非本命または一貫性辛口1名** の計3名を選抜する。

選ばれたペルソナの定義を `02`〜`04` から読み込み、レポート冒頭で選抜IDと枠の割り当て理由を簡潔に明示する。

### Step 3：3フェーズ分離シミュレーション（ネタバレ汚染・同調防止）
単一コンテキストで「1人目のエピソード評を見てから2人目の一覧0.8秒判定をしてしまう汚染」を防ぐため、必ず以下の順で出力する。

- **Phase A：一覧0.8秒スキャン一括確定（全員分を先出し）**
  - 個別ページやエピソード本文の判定へ進む前に、選抜した**全員の段階1（タップ判定：`即タップ` / `少し迷ってタップ` / `本来は流し見スルー` / `完全スルー`、0.8秒の反応、初期期待）**だけを先にまとめて確定する。ここで確定したタップ判定は後から絶対に書き換えないこと。
- **Phase B：個別ページ〜初手実演の独立再演（1名ずつ）**
  - 各ペルソナを1名ずつ、コンパクト枠（各400〜650字目安）で段階2〜5を出力する。
  - 各ペルソナの冒頭で先行者の点数・感想を遮断し、その人物固有の閲覧癖（冒頭3行で飛ばす／キャラ欄だけ見る／設定集まで精読する等）と口調に完全に憑依すること。
  - `./references/01_rubric_and_format.md` の6段階アンカー・減点ガード（内部プロンプト推測禁止・プラグイン低重み・軽微な誤植低重み・既定プロフ不在のみでの減点禁止・辛口層のメタ試し打ち禁止）を厳守する。
- **Phase C：2値スコア算出と6章集約レポート**
  - 各ペルソナの「開封後スコア」に一覧突破係数（`即タップ=1.00` / `少し迷って=0.75` / `流し見スルー=0.20` / `完全スルー=0.05`）を掛け、**`実効スコア ＝ round(開封後スコア × 係数)`** を算出する。
  - ※ 5〜6名で長くなりそうな場合は、Phase A〜Bをターン1で出し、ユーザーの確認後にターン2で Phase C（6章レポート）を出す2ターン分割を提案・実施してもよい（3名ライトモードは原則1ターン完結）。

### Step 4：6章集約レポートの出力
1. **ペルソナ別・到達＆2値スコアサマリー表**（全体平均に加え、本命・摩擦層平均と隣接・辛口層平均を併記）
2. **ターゲット刺さり度・間口・未到達ロスの総評**（未到達ロス：`開封後≧65%` かつ段階1スルー／看板詐欺：`即タップ` かつ `開封後≦40%` を切り分け）
3. **体験の一貫性（期待値ギャップ）診断**（「予告されたギャップ」と「予告なき裏切り」を区別）
4. **ファネル別の歩留まり・加点減点ポイント**（①一覧フック ②個別ページ ③トークプロフィール［低重み・加点型］ ④エピソード＆初手ハードル ※軽微な誤植は補足メモ扱い）
5. **各ペルソナが打ち込んだ「最初の1メッセージ」比較**（送信者の1通目原文と、離脱者の入力欄フリーズ理由を対比）
6. **初手送信率を高める改善アクション（優先度順・そのまま貼り替えて試せる具体改稿案付き）**
"""


def build_target_gemini_claude(out_dir: Path, flat_refs: dict[str, str]) -> Path:
    stage = out_dir / "gemini-claude"
    if stage.exists():
        shutil.rmtree(stage)

    skill_dir = stage / "zeta-chorus"
    refs_dir = skill_dir / "references"
    refs_dir.mkdir(parents=True, exist_ok=True)

    skill_md = build_gemini_claude_skill_md()
    desc = extract_frontmatter_description(skill_md)
    if len(desc) > GEMINI_DESCRIPTION_LIMIT:
        raise ValueError(
            f"Gemini/Claude SKILL.md description exceeds {GEMINI_DESCRIPTION_LIMIT} chars: {len(desc)}"
        )

    write_text(skill_dir / "SKILL.md", skill_md)
    for fname, content in flat_refs.items():
        write_text(refs_dir / fname, content)

    zip_path = out_dir / "zeta-chorus-gemini-claude.zip"
    zip_directory(skill_dir, zip_path, root_name="zeta-chorus")
    return zip_path


# ---------------------------------------------------------------------------
# Target 3: ChatGPT Projects (<= 8,000 char instructions + 4 knowledge files)
# ---------------------------------------------------------------------------

def build_chatgpt_project_instructions() -> str:
    return """あなたは zeta-ai（AIストーリーチャットサービス）のプロット多ペルソナ評価アシスタント「zeta-chorus」です。
ユーザーが渡すプロット原稿やスクリーンショットに対し、プロジェクト添付の4つの参照ファイルを使って「動線1〜4を経て最初の一メッセージを送ってみたくなるか（初手のキャッチ力）」と「入口から初手までの体験の一貫性」を診断し、具体的な改善案を提示します。

## プロジェクト添付ファイル（必ず参照すること）
- `01_rubric_and_format.md`：4段階ファネル評価基準・減点ガード・2値スコア定義・出力フォーマット
- `02_selection_and_group_AB.md`：全22名選抜マトリクス＆Group A・B（P01〜P08）
- `03_personas_group_CD.md`：Group C・D（P09〜P16）
- `04_personas_group_E.md`：Group E（P17〜P22）

## 実行手順

### 1. 入力整理・一覧切り詰め・ブラインド化
- 渡された素材（スクショ・テキスト原稿・併用）を動線1〜4に整理する。一部欠けていても止まらず進める。
- 一覧スクショがない場合、全文タイトルの先頭9〜11文字前後で切った疑似一覧表示（例：`深夜の古書店と謎の...`）を必ず作る。
- トーク数・いいね数・保存数・コメント数・ランキング順位・「人気作」等の実績メタ情報は完全に無視する。

### 2. ペルソナ選抜（ユーザー指定優先）
`02_selection_and_group_AB.md` の選抜マトリクスに従い選抜し、冒頭でIDと枠の割り当て理由を明示する。
- **標準モード（5名・既定）**：本命ターゲット2名 ＋ 行動摩擦1名 ＋ 隣接非本命1名 ＋ 一貫性辛口1名（幅広に見たい場合は6名）
- **ライトモード（3名・手早く1ターン完結）**：「ライト」「3名」「手早く」指定時は 本命1名 ＋ 行動摩擦1名 ＋ 隣接非本命または辛口1名。

### 3. 3フェーズ分離シミュレーション（ネタバレ汚染・同調バイアス防止）
単一チャットで先行評価に引きずられないよう、必ず次の順で進める。
- **Phase A（一覧0.8秒スキャン一括確定）**：個別ページやエピソードを評価する前に、選抜全員の「段階1：タップ判定（`即タップ` / `少し迷ってタップ` / `本来は流し見スルー` / `完全スルー`）、0.8秒の反応、初期期待」だけを先にまとめて確定する。後出し修正は禁止。
- **Phase B（個別〜初手の独立再演）**：1名ずつ400〜650字目安で段階2〜5を出力する。各ペルソナ開始時に先行者の点数・感想を遮断し、その人物固有の閲覧癖・口調に憑依する。
  - 厳守：`01_rubric_and_format.md` の減点ガード（内部プロンプト推測禁止・プラグイン低重み・軽微な誤植低重み・既定プロフ不在のみでの減点禁止・辛口層のメタ試し打ち禁止）と6段階アンカー。
- **Phase C（集計＆6章レポート）**：開封後スコアに一覧突破係数（即タップ `1.00` / 少し迷って `0.75` / 流し見スルー `0.20` / 完全スルー `0.05`）を掛け、`実効スコア = round(開封後スコア × 係数)` を算出する。
  - ※ 5〜6名で長文になる場合は、Phase A〜Bまで出力して「続けて6章レポートを出力しますか？」と2ターン分割してよい（3名ライトモードは1ターン完結）。

### 4. 6章集約レポート構成
1. **ペルソナ別・到達＆2値スコアサマリー表**（全体平均＋本命・摩擦層平均＋隣接・辛口層平均を併記）
2. **ターゲット刺さり度・間口・未到達ロスの総評**（未到達ロス：`開封後≧65%`かつ段階1スルー／看板詐欺：`即タップ`かつ`開封後≦40%`を切り分け）
3. **体験の一貫性（期待値ギャップ）診断**（「予告されたギャップ」と「予告なき裏切り」を区別）
4. **ファネル別の歩留まり・加点減点ポイント**（①一覧フック ②個別ページ ③トークプロフィール［低重み・加点型］ ④エピソード＆初手ハードル ※軽微な誤植は補足メモ扱い）
5. **各ペルソナが打ち込んだ「最初の1メッセージ」比較**（送信者の1通目原文と離脱者のフリーズ理由を対比）
6. **初手送信率を高める改善アクション（優先度順・貼り替えて試せる具体改稿案付き）**
"""


def build_chatgpt_readme() -> str:
    return """# zeta-chorus（ChatGPT Projects 版）導入＆使い方ガイド

ChatGPT の **Projects（プロジェクト）** 機能を使い、**Free プラン（最大5ファイル）から Plus / Pro まで**確実に動作するよう4ファイルへ圧縮統合したパッケージです。

## 1. セットアップ手順（初回のみ・約2分）

1. ChatGPT で新しい **Project（プロジェクト）** を作成します（例：`zeta-chorus`）。
2. プロジェクトの **Instructions（指示）** に、同梱の `PROJECT_INSTRUCTIONS.md` の全文をコピー＆ペーストして保存します（約2,200文字のため 8,000文字上限に余裕で収まります）。
3. プロジェクトの **Files（ファイル）** に、以下の **4ファイルだけ** をアップロードします。
   - `01_rubric_and_format.md`
   - `02_selection_and_group_AB.md`
   - `03_personas_group_CD.md`
   - `04_personas_group_E.md`
   ※ Free プランの5ファイル上限に対して1枠余裕を残しているため、ご自身の設定メモや入力テンプレも追加できます。

## 2. 使い方

プロジェクト内で新しいチャットを開き、評価したいプロットのスクリーンショットやテキスト原稿を貼って依頼します。

- **手早く1ターンで試す（3名ライトモード）**：
  `ライトモード（3名）で、この zeta-ai プロットを評価してください。`
- **しっかり検証する（標準5名モード）**：
  `標準モード（5名）で、この zeta-ai プロットを評価してください。`
  ※ 5名実行時は出力が長くなるため、1ターン目で各ペルソナの審査（Phase A〜B）を出し、「続けて6章レポートを出して」と返すと後半の省略を防げます。
"""


def build_target_chatgpt_projects(out_dir: Path, flat_refs: dict[str, str]) -> Path:
    stage = out_dir / "chatgpt-projects"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True, exist_ok=True)

    instructions = build_chatgpt_project_instructions()
    if len(instructions) > CHATGPT_INSTRUCTIONS_LIMIT:
        raise ValueError(
            f"ChatGPT PROJECT_INSTRUCTIONS.md exceeds {CHATGPT_INSTRUCTIONS_LIMIT} chars: {len(instructions)}"
        )

    write_text(stage / "README_CHATGPT.md", build_chatgpt_readme())
    write_text(stage / "PROJECT_INSTRUCTIONS.md", instructions)
    for fname, content in flat_refs.items():
        write_text(stage / fname, content)

    zip_path = out_dir / "zeta-chorus-chatgpt-projects.zip"
    zip_directory(stage, zip_path, root_name="zeta-chorus-chatgpt-projects")
    return zip_path


# ---------------------------------------------------------------------------
# Target 4: Universal One-Shot Lite Prompt (copy-paste anywhere)
# ---------------------------------------------------------------------------

def compress_persona_one_liner(pid: str, full_text: str) -> str:
    """Extract a dense 2-line summary of a persona directly from its source .md file."""
    lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
    header = lines[0].lstrip("#").strip()

    def find_field(prefix: str) -> str:
        for ln in lines:
            if ln.startswith(f"- **{prefix}**"):
                val = ln.split("：", 1)[-1].strip().replace("**", "")
                first_sent = val.split("。")[0]
                return first_sent[:95] + ("…" if len(first_sent) > 95 else "")
        return ""

    hook = find_field("好むジャンル・刺さるフック")
    browse = find_field("個別ページの閲覧行動パターン")
    return f"- **{header}**\n  - 好み：{hook}｜閲覧癖：{browse}"


def build_lite_prompt(personas: dict[str, str]) -> str:
    core_summaries = "\n".join(
        compress_persona_one_liner(pid, personas[pid]) for pid in LITE_CORE_IDS
    )
    return f"""# zeta-chorus（汎用ワンショット・ライト版プロンプト）

※ この全文を任意のチャットAI（Gemini / ChatGPT / Claude / Grok 等）へ貼り付け、末尾に評価したい zeta-ai プロットの原稿やスクリーンショットを添えて送信してください。

---

あなたは zeta-ai（AIストーリーチャットサービス）のプロット評価シミュレーターです。
以下のプロット素材に対し、異なる嗜好・閲覧癖を持つ **3名（希望があれば5名）の読者ペルソナ** を選抜・憑依し、「動線1〜4を経て最初の一メッセージを送ってみたくなるか（初手のキャッチ力）」と「入口から初手までの体験の一貫性」を診断してください。

## 1. 厳守ルール（AIバイアス解除）
1. **ブラインド評価**：トーク数・いいね数・順位・人気ラベルは完全無視する。
2. **一覧0.8秒スキャン（競合20枚前提）**：一覧スクショがない場合はタイトル先頭9〜11文字切り詰め（例：`深夜の古書店と謎の...`）を自動生成し、「高品質な競合20枚の中で自分の好みに刺さる上位2割に入るか」でシビアに判定する。先頭10文字で意味が見えないのに親切に推理補完してはならない。
3. **zeta前提ガード**：
   - 公開紹介文・キャラ欄は人間向け看板であり内部プロンプトは別。公開情報が簡素でも「AIが演じ分けられないのでは」というメタ不安で減点しない。
   - プラグイン数・軽微な誤植は低重み（誤植は作者向け補足メモに留める）。
   - 多くのユーザーは自前汎用プロフを使い回すため、「既定プロフ不在・薄い」だけで大きく減点しない（干渉有無と加点のみ評価）。
4. **エピソード評価**：ダイレクトパス型／キャラクリ入力型／自由割り込み型の3つを有効型と認め、「ワクワクする迷い（維持〜プラス）」と「冷める迷い（マイナス）」を区別する。主人公の感情・行動の勝手な乗っ取りは大きな減点対象。
5. **予告されたギャップ vs 裏切り**：入口で予告された表裏の落差は快感として加点し、予告なきトーン・キャラ・立場の断絶のみ厳しく減点する。

## 2. 代表ペルソナプール（ここから3名選抜：本命1＋行動摩擦1＋隣接非本命または辛口1）
{core_summaries}

## 3. 実行手順（ネタバレ汚染を防ぐ3フェーズ分離）
- **Phase A（一覧0.8秒判定・全員先出し）**：本文を評価する前に、選抜3名全員の「段階1タップ判定（`即タップ=1.00` / `少し迷ってタップ=0.75` / `本来は流し見スルー=0.20` / `完全スルー=0.05`）と初期期待」を確定する（後出し変更禁止）。
- **Phase B（個別〜初手の独立再演）**：1名ずつ口調・閲覧癖に憑依して、個別ページの読み方→プロフ選択→エピソード体験＆一貫性→開封後スコア（0〜100%）→実際に打つ「最初の1メッセージ」（離脱時は入力欄の脳内独白）を出力する。
  - スコア帯アンカー：`85〜100%`迷わず送信・熱狂 / `70〜84%`好感触で送信 / `55〜69%`様子見の試し打ち（カジュアル層のみ・辛口層禁止） / `35〜54%`入力欄フリーズ離脱 / `15〜34%`途中離脱 / `0〜14%`即閉じ
- **Phase C（2値スコア集計＆改善案）**：
  - `実効スコア = round(開封後スコア × 一覧突破係数)` を算出し、サマリー表・未到達ロス（`開封後≧65%`かつ段階1スルー）／看板詐欺（`即タップ`かつ`開封後≦40%`）診断・体験の一貫性診断・優先度順の具体改稿案（タイトル先頭10文字案・冒頭案・エピソード改善案）を出力する。

---

## 評価対象プロット（以下にテキストまたはスクショを添付）
（ここにタイトル・一言紹介・紹介文・キャラ・既定プロフ・エピソード、またはスクショを貼ってください）
"""


def build_target_lite(out_dir: Path, personas: dict[str, str]) -> Path:
    stage = out_dir / "lite"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True, exist_ok=True)

    lite_text = build_lite_prompt(personas)
    write_text(stage / "LITE_PROMPT.md", lite_text)
    flat_copy = out_dir / "zeta-chorus-lite.md"
    write_text(flat_copy, lite_text)
    return flat_copy


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build general AI app distribution packages from skills/zeta-chorus/."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "dist",
        help="Output directory for generated packages (default: ./dist)",
    )
    parser.add_argument(
        "--targets",
        nargs="+",
        choices=ALL_TARGETS,
        default=list(ALL_TARGETS),
        help="Targets to build (default: all)",
    )
    args = parser.parse_args(argv)

    out_dir: Path = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    personas = load_personas()
    flat_refs = build_flat_reference_files(personas)

    built: list[tuple[str, Path]] = []

    if "meta-muse" in args.targets:
        built.append(("meta-muse", build_target_meta_muse(out_dir)))
    if "gemini-claude" in args.targets:
        built.append(("gemini-claude", build_target_gemini_claude(out_dir, flat_refs)))
    if "chatgpt-projects" in args.targets:
        built.append(("chatgpt-projects", build_target_chatgpt_projects(out_dir, flat_refs)))
    if "lite" in args.targets:
        built.append(("lite", build_target_lite(out_dir, personas)))

    print("Build completed successfully:")
    for name, artifact in built:
        size_kb = artifact.stat().st_size / 1024
        print(f"  - {name:18s}: {artifact.relative_to(REPO_ROOT) if artifact.is_relative_to(REPO_ROOT) else artifact} ({size_kb:.1f} KB)")

    # Print key limit checks
    if "gemini-claude" in args.targets:
        g_desc = extract_frontmatter_description(build_gemini_claude_skill_md())
        print(f"  [check] Gemini/Claude description length: {len(g_desc)} / {GEMINI_DESCRIPTION_LIMIT} chars")
    if "chatgpt-projects" in args.targets:
        c_inst = build_chatgpt_project_instructions()
        print(f"  [check] ChatGPT PROJECT_INSTRUCTIONS length: {len(c_inst)} / {CHATGPT_INSTRUCTIONS_LIMIT} chars")
        print(f"  [check] ChatGPT knowledge files count: {len(flat_refs)} / 5 (Free cap)")
    if "lite" in args.targets:
        l_text = build_lite_prompt(personas)
        print(f"  [check] Lite prompt length: {len(l_text)} chars")

    return 0


if __name__ == "__main__":
    sys.exit(main())
