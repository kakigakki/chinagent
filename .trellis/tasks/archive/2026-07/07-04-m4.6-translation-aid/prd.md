# M4.6 翻译辅助·理解侧 V1

## Goal

「对话只用中文」（07-04 决策）砍掉了学习者的理解逃生通道，本期做**受控补偿**：让用户在
需要时（tap）拿到翻译/释义，且每次求助都回收成学习信号。完整发散/假设见 `docs/discovery-translation.md`。
**设计铁律**：① tap 才出现，绝不默认展示（求助成本略高于猜测）② 每次求助 → 学习信号
③ 对话流里小梅永远只说中文——翻译/释义全部长在 UI 层，**绝不进对话上下文回灌 LLM**。

## Requirements（V1）

### R1. 点词查义（差异化核心）
- 后端 `jieba` 分词：把小梅的一条消息切成词。
- 前端把小梅消息渲染成**可点的词**；点一个词 → 弹层显示 **拼音 + 语境日语义**
  （LLM「在这句里的意思」，不是干巴巴词典义——这是比词典 App 强的点；带词性可选）。
- 弹层里一个「加入生词本」按钮（见 R3）。
- 与拼音标注（M3.5 的 PinyinText）共存：拼音开关开时词上仍显示 ruby 注音。

### R2. 整句翻译（HSK1-2 刚需）
- 小梅每条回复配一个小小的折叠「訳」按钮；点开 → 该句**日语全文**翻译（LLM），再点收起。
- 默认收起（tap 才出现）；按消息缓存，别重复请求。

### R3. 翻译即信号（求助→学习）
- 点词查义弹层的「加入生词本」→ 调 `POST /vocab`，`source="clicked"`（接上 M4.5 预留的枚举）。
- 复用已有 addVocab；把 define 已算出的 pinyin/meaning_ja 一起传，避免再走一次 LLM
  （扩 AddVocabRequest 收可选 pinyin/meaning_ja/source；缺省仍走原逻辑）。
- 加入后给个轻确认（toast 或按钮变「已加入」）；理想带撤销，V1 可先「已加入」即可。

## Constraints

- 新依赖仅 `jieba`（分词标准件）；其余复用 pypinyin(M3.5)/complete_structured/vocab_store(M4.5)。
- 翻译/分词/查义**不碰 detect 的黄金集 prompt**，不进 /chat 的对话上下文——evals 免跑。
- 后端教材级注释；前端遵守 CLAUDE.md 原子 CSS 优先、popover 别加常开 display（M4.4 教训）。
- 成本：查义/翻译都是短 LLM 调用，按需触发（tap）；同文本/同词可缓存。

## Out of Scope（phase 2）
- 埋点（档位×粒度×频率、同句重复展开率）——缺分析 sink，且属验证设施。
- 「日本語で書く」假门（日→中表达辅助的需求验证）。

## Acceptance Criteria

- [x] 点小梅消息里的一个词 → 弹层出拼音 + 语境日语义（transcript/截图存 research/）。
- [x] 弹层「加入生词本」→ 该词进生词本、source=clicked（不重复走 LLM 补义）。
- [x] 小梅每条回复有「訳」折叠按钮，点开出日语整句翻译、可收起、缓存。
- [x] 拼音开关开时，可点词上仍有 ruby 注音（两功能共存不打架）。
- [x] 翻译/查义均不进对话上下文（下一轮发给 LLM 的 messages 不含它们）。
- [x] pytest 133 / ruff / npm build 全绿；未动 detect prompt（evals 免跑）。
