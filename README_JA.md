# Val-Boost — 公式 Valhalla LLM Boost フレームワーク

[English](README.md) | [中文](README_ZH.md) | [日本語](README_JA.md)

[![Official P0](https://img.shields.io/badge/official_P0-30%2F30-0A7A3E)](experiments/official-local-dual-strengthen-20261126/official_p0_summary.json)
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

公式の証拠取り込み上限は非空行 1–100、各行最大 500 文字です。ウィンドウ制限は通常正答率とは別に記録し、正しい棄答としては数えません。公式経路は `require_complete_verification` を緩めず、`n_ctx` も上げません。

## 最新の公式実験（2026-11-26）

双強補強を公式経路に入れたあとの、完了済み公式ローカル P0。凍結 30 問ゴールド（回答すべき 10、棄答すべき 20）。時刻はすべて **Asia/Taipei（UTC+8）** です。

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

この実行では操作者がローカルモデルをバインドしました。そのモデルは本リポジトリに**含まれません**。要約は [experiments/official-local-dual-strengthen-20261126/](experiments/official-local-dual-strengthen-20261126/) にあります。

## 同一ベース対照（製品スコアではない）

同じバインドモデル、同じ凍結ゴールドと `score_v2` / `v2_window` で、公式 Boost **なし**（Fate の整理 / 検証 / complete / `decide_official_output` なし）。ライタは 50 行本文のみを読みます。窓は 22:10:50–22:11:28 Asia/Taipei（UTC+8）。

| アーム | 通常 | 回答 | 棄答 | トークン | 平均 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 公式 Boost（製品） | **30/30** | 10/10 | 20/20 | 354,018 | 30.376 |
| バインドモデル、公式 Boost なし | 24/30 | 10/10 | 14/20 | 54,662 | 1.267 |

利得：通常 **+6**。すべて棄答すべき項目（source_conflict +5、missing_evidence +1）。回答すべき項目は 10/10 のまま。公式経路は Fate プローブが支配的なため、遅くトークンも多い。同日の未適合メタデータアームは 30 問すべてで `n_ctx=2048` を超過（文脈判断の証拠のみ。ここでは再実行していない）。

Boost なしアームは**製品スコアではありません**。hybrid.resolve() は実行していません。その経路はネイティブ復号ヘッドを必要とし、`hybrid.resolve()` を変更せずに正直な同一ベース対照にできないため、同関数は未変更です。

## 業界 / 適合評価（通常の製品スコアではない）

| 評価 | ライセンス / 条件 | 公式経路の結果 |
| --- | --- | --- |
| 公式 RULER（NVIDIA/RULER） | ジェネレータは Apache-2.0；NVIDIA は研究用途と明示；公式 QA は SQuAD / HotpotQA（未実行） | 公式 13 タスク / 4K–128K スコアなし。公開バンドは 4K トークンからで、バインドモデルの `n_ctx=2048` を超える。4K 規模の長さプローブ 1 回は 32.924 s で活性化・完了し、未検証の棄答。これは RULER タスクスコアではなく、正しい棄答としても数えない。 |
| 公式 LongBench v2（THUDM / zai-org） | Apache-2.0；ソースごとの条件があり得る；503 問、文脈 8k–2M 語 | 通常スコアなし。公式 “short” は既に 8,474 語から。503 問中 0 問が 2048 語以下。公式取り込み上限（100×500）が ask 前に試行を遮断（`parse_document`）。公式項目の再整形・切り詰めはしていない。 |
| CRAG | CC BY-NC 4.0 | 未実行。公式の商用スコアとしては用いない。 |
| NoLiMa | Adobe Research License（学術研究・教育。商用製品開発を除外） | 未実行。公式の商用スコアとしては用いない。 |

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
