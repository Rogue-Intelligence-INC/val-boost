# Val-Boost — 官方 Valhalla LLM Boost 框架

[English](README.md) | [中文](README_ZH.md) | [日本語](README_JA.md)

[![Official P0](https://img.shields.io/badge/official_P0-30%2F30-0A7A3E)](experiments/official-local-dual-strengthen-20261126/official_p0_summary.json)
[![Lifted limits](https://img.shields.io/badge/lifted_limits-n_ctx%3D32768-2F6FED)](experiments/official-unbounded-context-20261126/)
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

官方证据摄入上限为 1–100 条非空行，每行最多 500 字符。窗口限制与普通正确率分开记录，绝不计为正确拒答。官方路径不放宽 `require_complete_verification`。官方跑手本身不提高 `n_ctx`；产品默认官方 P0 使用 2048 窗口。后来的抬限套件使用操作方启动的服务器 `-c 32768`，那些分数不是产品默认 2048 官方成绩。

## 最新实验：抬限服务器 `-c 32768`（2026-11-27）

> **这不是产品默认 2048 官方成绩。** 若干 JSON 仍写着 `n_ctx=2048` 或 `n_ctx_raised=false`，对外一律以服务器 `-c 32768` 为准。官方臂与无 Boost 臂在样本数或任务集合不同时，不可混成同一均分。

时间均为 **Asia/Taipei（UTC+8）**。完整表格见 [experiments/official-unbounded-context-20261126/](experiments/official-unbounded-context-20261126/) 与 [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)。本次由操作方绑定本地模型，该模型**不在**本仓库中。

```mermaid
flowchart LR
  A["服务器 -c 32768"] --> B["官方路径能 pack 构造 32K"]
  A --> C["官方 P0 仍是 30/30"]
  A --> D["该答却过度拒答仍在"]
  D --> E["RULER 官方已评分项均为 0"]
  D --> F["LongBench 已完成 8 题均无选项"]
```

| 项目 | 官方 Boost | 无官方 Boost（对照，不是产品分） |
| --- | --- | --- |
| 官方 P0 | **30/30**（10/10 + 20/20），窗口 0 | 24/30（10/10 + 14/20） |
| 机制窗口 / 持出 grounding | 8/8 · 5/8（3 题该答未答，0 误发） | 8/8 · 8/8（合计 16/16） |
| Needle | 4/4 | 4/4 |
| versioned order | 4/12（mixed 2/6，reversed 2/6；8 题该答拒答，0 误发） | 12/12 |
| SQuAD first-40 EM/F1 · decision | 50.0/55.17 · 24/40（HasAns 4/20，NoAns 20/20） | 37.5/51.81 · 29/40 |
| SQuAD next-40 EM/F1 · decision | 50.0/51.67 · 22/40（3/20 + 19/20） | 40.0/55.49 · 29/40 |
| P2 构造阶梯（14:53 结束） | **16/16** 全 ok，`window=False`；4K/8K/16K/32K 都能 pack 完 | 普通正确率 9/12：4K 4/4、8K 4/4；16K 仅 absent 通过；32K 四题 `capacity_blocked`，不计入 |
| 历史 800 行 | scored 6/12（针/改写/注入因过度拒答失败；swap/absent/premise 作为正确拒答通过；conflict 只观察不计分） | scored 3/12 |
| 官方协议 RULER 子集（17:53 结束；**不是** 500 样本已发表带宽均分） | 4K/8K/16K/32K 已评分项均为 0；16K `niah_multikey_1` 为 `transport_error`，未计分。`qa_1`/`qa_2` 未跑。64K/128K 未跑 | N=5，任务也更多，**不可同比**：4K 48.0（50）、8K 52.73（55）、16K 56.0（55）、32K 61.58（55） |
| LongBench v2 未裁短 | 约 20:00 暂停。503 题官方 dump 中约 34 题能装进 32768。已完成官方 8 题全部 `pred=None` / `ok=False`。第 9 题做到一半被中止。不是 503 题均分 | 对照臂未开始 |

SQuAD 数字只是子集，不是完整 dev 或榜分数。官方 P0 token 530,820，对照 54,662，官方更慢。本轮官方 P0 上，补充回答 30/30 均调用，9 题建议作答；双强补强在 6 道金标拒答题上触发，最终 Fate 均拒答（其中 1 道补充回答曾想出答案被 Fate 压回）。这两步解释不了 RULER / LongBench 的过度拒答。

放开 2048 后，官方路径能打包更长材料（含 32K 构造题），但该答却过度拒答并未消失。

CRAG（CC BY-NC 4.0）与 NoLiMa（Adobe Research License，排除商业产品开发）未作为官方商业或产品开发成绩来跑。`server/serve()` 仍推迟。256K 硬件放不下。

## 产品默认官方 P0（2026-11-26，`n_ctx=2048`）

该目录**未被覆盖**：[experiments/official-local-dual-strengthen-20261126/](experiments/official-local-dual-strengthen-20261126/)。冻结 30 题金标（应回答 10、应拒答 20）。时间均为 **Asia/Taipei（UTC+8）**。

| 项目 | 官方结果 |
| --- | --- |
| 普通正确率（不含窗口） | **30/30**（回答 10/10，拒答 20/20） |
| 窗口限制 / 传输错误 | 0 / 0 |
| 分项 | 缺证 10/10，源冲突 10/10，近名实体 10/10 |
| 官方理由 | joint_answer 10，one_or_more_facets_unverified 12，model_abstained 8 |
| 双强补强次数 | 6（仍由 Fate 最后裁决；未核实的提议未发出） |
| 运行窗口 | 21:36:32–21:51:43 |
| 单题耗时 | 合计 911.268 s，均值 30.376 s，最小 18.847 s，最大 38.095 s |
| LLM token | 合计 354,018（prompt 312,481 + completion 41,537） |
| token 拆分 | Fate 探针 284 次 / 329,910；写头 66 次 / 24,108 |

同一绑定模型对照（不是产品分数）：官方 30/30，无 Boost 24/30（应拒 20/20 对 14/20）。增益 +6，全部来自应拒。未运行也未修改 `hybrid.resolve()`。本轮 32768 P0 也是 30/30，但耗时、token 与发射理由不同，不得混报为这次 2048 成绩。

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
