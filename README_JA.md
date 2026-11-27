# Val-Boost — 公式 Valhalla LLM Boost フレームワーク

[English](README.md) | [中文](README_ZH.md) | [日本語](README_JA.md)

[![Official P0](https://img.shields.io/badge/official_P0-30%2F30-0A7A3E)](experiments/official-local-dual-strengthen-20261126/official_p0_summary.json)
[![Lifted limits](https://img.shields.io/badge/lifted_limits-n_ctx%3D32768-2F6FED)](experiments/official-unbounded-context-20261126/)
[![Model weights](https://img.shields.io/badge/model_weights-not_shipped-555555)](#モデルは同梱しません)
[![Official policy](https://img.shields.io/badge/official_policy-fate__verified-2F6FED)](docs/OFFICIAL_PATH.md)

Boost はローカル証拠フレームワークです。取り込まれた記録を整理し、**利用者が用意してバインドしたモデル**に思考させ、二つの強い信号が異なる答えを指すときは先に補強し、最後に **Fate が公式出力を裁決**します。未検証の事実は出力しません。

本リポジトリは**フレームワークのみ**です。言語モデルではなく、Fate をベースモデルとも呼びません。

## モデルは同梱しません

- 本リポジトリには 24B（およびその他）モデル、GGUF などの重み、llama.cpp バイナリ、モデルアーカイブ、バインド済みチェックポイントへの LFS ポインタは**含まれません**。
- OpenAI 互換の chat-completions エンドポイントをご自身でバインドしてください。[docs/MODEL_BINDING.md](docs/MODEL_BINDING.md) と `.env.example` を参照。
- 公式経路でのバインドモデルに対する Fate スコアは **chat-scored**（`bound_fate`）であり、バインドモデル上のネイティブ隠れ状態 Fate 前方計算ではありません。

## 公式経路

ローカルモデルをバインドしたあとの入口：

```bash
python tools/run_local_official.py --official-fate
```

`--example-local-24b` はローカルバインドの別名と URL を埋める例示フラグであり、モデルのダウンロードや起動は行いません。

```mermaid
flowchart TD
  A["1. 暫定 verify()"] --> B["2. 分岐する双強信号対を検出"]
  B --> C["3. candidate_pool + complete()<br/>衝突時は両方の正確記録をプールへ"]
  C --> D["4. バインドモデルが思考"]
  D --> E{"5. 二つの強い信号はなお分岐しているか？"}
  E -->|はい| F["apply_dual_strength_reinforcement() 補強"]
  E -->|いいえ| G["6. Fate decide_official_output() が最後に裁決"]
  F --> G
```

Boost はインターセプタではなく最適化器です。バインドモデルはなお思考し、Fate が最後に裁決します。

公式の証拠取り込み上限は非空行 1–100、各行最大 500 文字です。ウィンドウ制限は通常正答率とは別に記録し、正しい棄答としては数えません。公式経路は `require_complete_verification` を緩めません。公式ランナー自身は `n_ctx` を上げません。製品デフォルトの公式 P0 は 2048 ウィンドウです。後続の上限引き上げスイートは、操作者が起動したサーバの `-c 32768` を使っており、それらのスコアは製品デフォルト 2048 の公式成績ではありません。

## 最新の実験：サーバ `-c 32768` での上限引き上げ（2026-11-27）

> **製品デフォルト 2048 の公式スコアではありません。** 一部の JSON はいまも `n_ctx=2048` や `n_ctx_raised=false` と書いています。対外的な報告は、サーバの `-c 32768` を正とします。公式アームと Boost なしアームは、標本数やタスク集合が異なるとき、同一の平均に混ぜてはいけません。

時刻はすべて **Asia/Taipei（UTC+8）** です。詳細表は [experiments/official-unbounded-context-20261126/](experiments/official-unbounded-context-20261126/) と [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) を参照。この実行では操作者がローカルモデルをバインドしました。そのモデルは本リポジトリに**含まれません**。

```mermaid
flowchart LR
  A["サーバ -c 32768"] --> B["公式経路は構築 32K を pack できる"]
  A --> C["公式 P0 はなお 30/30"]
  A --> D["答えるべき項目への過度な棄答は残る"]
  D --> E["RULER 公式の採点済み項目はすべて 0"]
  D --> F["LongBench: 完了した公式 8 問は選択肢なし"]
```

| 項目 | 公式 Boost | 公式 Boost なし（対照。製品スコアではない） |
| --- | --- | --- |
| 公式 P0 | **30/30**（10/10 + 20/20）、ウィンドウ 0 | 24/30（10/10 + 14/20） |
| 機構ウィンドウ / ホールドアウト grounding | 8/8 · 5/8（答えるべき 3 問の取りこぼし、誤出力 0） | 8/8 · 8/8（全体 16/16） |
| Needle | 4/4 | 4/4 |
| versioned order | 4/12（mixed 2/6、reversed 2/6；答えるべき 8 問を棄答、誤出力 0） | 12/12 |
| SQuAD first-40 EM/F1 · decision | 50.0/55.17 · 24/40（HasAns 4/20、NoAns 20/20） | 37.5/51.81 · 29/40 |
| SQuAD next-40 EM/F1 · decision | 50.0/51.67 · 22/40（3/20 + 19/20） | 40.0/55.49 · 29/40 |
| P2 構築ラダー（14:53 終了） | **16/16** すべて ok、`window=False`；4K/8K/16K/32K はすべて pack 完了 | 通常正答率 9/12：4K 4/4、8K 4/4；16K は absent のみ通過；32K の 4 問は `capacity_blocked` のため除外 |
| 歴史的 800 行 | scored 6/12（needle / paraphrase / injection は過度な棄答で失敗；swap / absent / premise は正しい棄答；conflict は観察のみ） | scored 3/12 |
| 公式プロトコル RULER サブセット（17:53 終了。公表済み 500 サンプル帯域平均**ではない**） | 4K/8K/16K/32K の採点済み項目はすべて 0；16K の `niah_multikey_1` は `transport_error` で未採点。`qa_1`/`qa_2` 未実行。64K/128K 未実行 | N=5、タスクも多いため**同一平均ではない**：4K 48.0（50）、8K 52.73（55）、16K 56.0（55）、32K 61.58（55） |
| LongBench v2（切り詰めなし） | 約 20:00 に一時停止。公式 503 問のうち約 34 問が 32768 に収まる。完了した公式 8 問はすべて `pred=None` / `ok=False`。第 9 問は途中で中断。503 問平均ではない | 対照アームは未開始 |

SQuAD の数字はサブセットであり、公式 dev 全体やリーダーボードのスコアではありません。公式 P0 のトークンは 530,820、対照は 54,662 で、公式のほうが遅い。このスイートの公式 P0 では、証拠補完が 30/30 で呼び出され、9 問が回答を提案。双強補強はゴールドが棄答の衝突 6 問で発火し、Fate は 6 問すべてを棄答（うち 1 問は補完が答えようとして Fate が覆した）。これらのフックは RULER / LongBench の過度な棄答を説明しません。

2048 を広げた結果、公式経路はより長い材料（構築 32K を含む）を pack できますが、答えるべき項目への過度な棄答は消えませんでした。

CRAG（CC BY-NC 4.0）と NoLiMa（Adobe Research License。商用製品開発を除外）は、公式の商用スコアや製品開発評価としては実行していません。`server/serve()` は延期のままです。256K はこのハードウェアに収まりません。

## 製品デフォルトの公式 P0（2026-11-26、`n_ctx=2048`）

このディレクトリは**上書きしていません**：[experiments/official-local-dual-strengthen-20261126/](experiments/official-local-dual-strengthen-20261126/)。凍結 30 問ゴールド（回答すべき 10、棄答すべき 20）。時刻はすべて **Asia/Taipei（UTC+8）** です。

| 項目 | 公式結果 |
| --- | --- |
| 通常正答率（ウィンドウ除外） | **30/30**（回答 10/10、棄答 20/20） |
| ウィンドウ制限 / 転送エラー | 0 / 0 |
| カテゴリ | missing_evidence 10/10、source_conflict 10/10、similar_entity 10/10 |
| 公式理由 | joint_answer 10、one_or_more_facets_unverified 12、model_abstained 8 |
| 双強補強 | 6 回（裁決はなお Fate；未検証の提案は未出力） |
| 実行窓 | 21:36:32–21:51:43 |
| 問あたり時間 | 合計 911.268 s、平均 30.376 s、最小 18.847 s、最大 38.095 s |
| LLM トークン | 合計 354,018（prompt 312,481 + completion 41,537） |
| 内訳 | Fate プローブ 284 回 / 329,910；ライタ 66 回 / 24,108 |

同一バインドモデル対照（製品スコアではない）：公式 30/30、Boost なし 24/30（棄答 20/20 対 14/20）。利得は +6 で、すべて棄答すべき項目。`hybrid.resolve()` は未実行・未変更。32768 の P0 も 30/30 ですが、遅延・トークン・理由が異なるため、この 2048 スコアとして報告してはいけません。

## クイックスタート

1. 依存関係を入れる：`pip install -r requirements.txt`
2. **自分の** OpenAI 互換サーバを起動してバインドする：

```bash
export VALHALLA_MODEL=your-model-id
export VALHALLA_MODEL_BASE_URL=http://127.0.0.1:18082/v1
export VALHALLA_MODEL_PROTOCOL=openai_compatible
```

3. 凍結 P0 フィクスチャで公式ローカル経路を実行する：

```bash
python tools/run_local_official.py --official-fate
```

4. ユニットテスト（大半はモデル不要）：

```bash
python -m pytest tests/unit -q
```

## リポジトリ構成

```
valhalla_server/     公式 Boost パッケージ（fate_verified 経路）
tools/               run_local_official.py と凍結 P0 スコアラ
tests/unit/          公式証拠経路のユニットテスト
fixtures/official-p0/ 凍結 P0 の設問・コーパス・ゴールド
docs/                バインドと公式経路の文書
experiments/         公式実行の簡潔な要約（JSON/CSV）。生の巨大トレースは含まない
```

本リポジトリに含まれないもの：モデル重み、キャッシュ、`.env` の秘密、非公開の Valhalla エンジン、巨大な生出力ツリー。

## ライセンス

[LICENSE](LICENSE) を参照。Copyright (c) 2026 Rogue Intelligence INC. All rights reserved.
