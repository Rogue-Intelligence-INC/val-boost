# Val-Boost — 官方 Valhalla LLM Boost 框架

[English](README.md) | [中文](README_ZH.md) | [日本語](README_JA.md)

[![Official P0](https://img.shields.io/badge/official_P0-30%2F30-0A7A3E)](experiments/official-local-dual-strengthen-20261126/official_p0_summary.json)
[![Model weights](https://img.shields.io/badge/model_weights-not_shipped-555555)](#模型不随仓库提供)
[![Official policy](https://img.shields.io/badge/official_policy-fate__verified-2F6FED)](docs/OFFICIAL_PATH.md)

Boost 是本地证据框架：整理已摄入记录，让**由你提供的绑定模型**思考；当两个强信号指向不同答案时先做补强，最后由 **Fate 裁决官方输出**。未经核实的事实不会被发出。

本仓库只提供框架。它不是语言模型，Fate 也不是底座模型。

## 模型不随仓库提供

- 本仓库**不包含** 24B 或任何模型、GGUF 或其他权重、llama.cpp 二进制、模型压缩包，也不包含指向绑定权重的 LFS 指针。
- 请自行绑定 OpenAI 兼容的 chat-completions 接口。见 [docs/MODEL_BINDING.md](docs/MODEL_BINDING.md) 与 `.env.example`。
- 官方路径上对绑定模型的 Fate 计分是 **chat-scored**（`bound_fate`），不是绑定模型上的原生隐状态 Fate 前向。

## 官方路径

绑定本地模型之后的入口：

```bash
python tools/run_local_official.py --official-fate
```

`--example-local-24b` 只是填写本地绑定别名与 URL 的示例参数，不会下载或启动模型。

```mermaid
flowchart TD
  A["1. 预备 verify()"] --> B["2. 检测分歧的双强信号对"]
  B --> C["3. candidate_pool + complete()<br/>冲突时两条精确记录都进入候选池"]
  C --> D["4. 绑定模型思考"]
  D --> E{"5. 两个强信号是否仍分歧？"}
  E -->|是| F["apply_dual_strength_reinforcement() 补强"]
  E -->|否| G["6. Fate decide_official_output() 最后裁决"]
  F --> G
```

Boost 是优化器，不是拦截器：绑定模型仍然思考，Fate 仍然最后裁决。

官方证据摄入上限为 1–100 条非空行，每行最多 500 字符。窗口限制与普通正确率分开记录，绝不计为正确弃答。官方路径不放宽 `require_complete_verification`，也不提高 `n_ctx`。

## 最新官方实验（2026-11-26）

双强补强接入官方路径后的完整官方本地 P0。冻结 30 题金标（应回答 10、应弃答 20）。时间均为 **Asia/Taipei（UTC+8）**。

| 项目 | 官方结果 |
| --- | --- |
| 普通正确率（不含窗口） | **30/30**（回答 10/10，弃答 20/20） |
| 窗口限制 / 传输错误 | 0 / 0 |
| 分项 | 缺证 10/10，源冲突 10/10，近名实体 10/10 |
| 官方理由 | joint_answer 10，one_or_more_facets_unverified 12，model_abstained 8 |
| 双强补强次数 | 6（仍由 Fate 最后裁决；未核实的提议未发出） |
| 运行窗口 | 21:36:32–21:51:43 |
| 单题耗时 | 合计 911.268 s，均值 30.376 s，最小 18.847 s，最大 38.095 s |
| LLM token | 合计 354,018（prompt 312,481 + completion 41,537） |
| token 拆分 | Fate 探针 284 次 / 329,910；写手 66 次 / 24,108 |

本次运行由操作方绑定本地模型。该模型**不在**本仓库中。精简纪要见 [experiments/official-local-dual-strengthen-20261126/](experiments/official-local-dual-strengthen-20261126/)。

## 同基座对照（不是产品分数）

同一绑定模型、同一冻结金标与 `score_v2` / `v2_window`，**不走**官方 Boost（无 Fate 整理 / 核实 / complete / `decide_official_output`）。写手只读 50 行正文。窗口 22:10:50–22:11:28 Asia/Taipei（UTC+8）。

| 臂 | 普通 | 回答 | 弃答 | Token | 均值 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 官方 Boost（产品） | **30/30** | 10/10 | 20/20 | 354,018 | 30.376 |
| 绑定模型、无官方 Boost | 24/30 | 10/10 | 14/20 | 54,662 | 1.267 |

增益：**+6** 普通正确，全部来自应弃答题（源冲突 +5，缺证 +1）。应回答仍为 10/10。官方路径更慢、token 更多，因为探针占主导。同日未拟合的元数据臂曾在全部 30 题上溢出 `n_ctx=2048`（仅作上下文判断证据，本次未重跑）。

无 Boost 臂**不是**产品分数。未运行 hybrid.resolve()：该路径需要原生解码头，若强行改 `hybrid.resolve()` 对照会不诚实；该函数保持未改。

## 行业 / 适合的评测（不是普通产品分数）

| 评测 | 许可 / 条款 | 官方路径结果 |
| --- | --- | --- |
| 官方 RULER（NVIDIA/RULER） | 生成器 Apache-2.0；NVIDIA 标明仅供研究；官方 QA 使用 SQuAD / HotpotQA（未跑） | 无官方 13 任务 / 4K–128K 分数：公布档位从 4K token 起，高于绑定模型的 `n_ctx=2048`。一次 4K 量级长度探针在 32.924 s 内激活并完成，结果为未核实弃答。这**不是** RULER 任务分，也**不计**为正确弃答。 |
| 官方 LongBench v2（THUDM / zai-org） | Apache-2.0；来源条款可能另有约定；503 题，上下文 8k–2M 词 | 无普通分数。官方 “short” 项已从 8,474 词起；503 题中 0 题 ≤2048 词。官方摄入上限（100×500）在 ask 前阻断了尝试项（`parse_document`）；未改写或截断官方题目。 |
| CRAG | CC BY-NC 4.0 | 未跑。不用作官方商业分数。 |
| NoLiMa | Adobe Research License（学术研究/教学；排除商业产品开发） | 未跑。不用作官方商业分数。 |

## 快速开始

1. 安装依赖：`pip install -r requirements.txt`
2. 启动**你自己的** OpenAI 兼容服务并绑定：

```bash
export VALHALLA_MODEL=your-model-id
export VALHALLA_MODEL_BASE_URL=http://127.0.0.1:18082/v1
export VALHALLA_MODEL_PROTOCOL=openai_compatible
```

3. 在冻结的 P0 夹具上跑官方本地路径：

```bash
python tools/run_local_official.py --official-fate
```

4. 单元测试（多数检查不需要模型）：

```bash
python -m pytest tests/unit -q
```

## 仓库结构

```
valhalla_server/     官方 Boost 包（fate_verified 路径）
tools/               run_local_official.py 与冻结 P0 计分器
tests/unit/          官方证据路径单元测试
fixtures/official-p0/ 冻结的 P0 题目、语料与金标
docs/                绑定与官方路径文档
experiments/         精简的官方运行纪要（JSON/CSV），不含原始大轨迹
```

本仓库不含：模型权重、缓存、`.env` 密钥、私有 Valhalla 引擎，或庞大的原始输出树。

## 许可

见 [LICENSE](LICENSE)。Copyright (c) 2026 Rogue Intelligence INC. All rights reserved.
