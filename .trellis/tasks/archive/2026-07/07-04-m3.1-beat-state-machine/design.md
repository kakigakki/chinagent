# M3.1 技术设计

## 数据流

```
前端（指针的唯一持有者）
  beatIndex ref（startScript→0）
  ├─ POST /chat/stream {messages, script_id, beat_index, hsk_level}
  │     └─ build_script_system_prompt(script, beat_index)   ← 只拼当前+下一节点
  │        + hsk 小节 + review 小节（既有）
  └─ POST /detect {messages, script_id, beat_index, hsk_level}
        └─ build_detect_prompt(checklist, beat=当前节点)     ← 附「节点期待」
           → DetectOutput{errors, reviews, beat_completed}
              └─ 前端：beat_completed=true → beatIndex.value += 1
```

指针滞后一轮生效（本轮判定 → 下轮 prompt），换来的是零新增调用、后端零状态。

## 模块改动

### 1. `schemas/chat.py`
- `ChatRequest` + `beat_index: int | None = None`（`ge=0`）+ `hsk_level: int | None = None`（`ge=1, le=6`）。

### 2. `services/scripts.py`
- `build_script_system_prompt(script, beat_index: int | None = None)`：
  - `None` → 现行为**逐字不变**（全 beats + 「自己判断进度」段；CLI/兼容）。
  - `0 <= i < len(beats)` → 「## 当前节点（第 {i+1}/{N} 步）」（intent/ai_prompt/expect 全给）
    + 「## 下一节点（预告，别提前演）」（只给 intent）+ 运行方式改写：
    「只演当前节点；完成与否由系统判定，你不用自己判断进度，也不要重复之前节点的内容」。
    分支/升降档/interference 等小节保留（它们不随节点变化）。
  - `i >= len(beats)` → 收尾模式：「所有节点已完成：自然收尾 + 一两句肯定用户这次的表现，别开新任务」。
- 全 beats 概览**不再**给（省 token 的主要来源）；「完成标志」仅在最后一个节点和收尾模式给。

### 3. `prompts/detect.py`
- `build_detect_prompt(checklist, beat: Beat | None = None)`：beat 为 None 时与现状**逐字一致**
  （黄金集/evals 不受影响）。非 None 追加小节：
  「# 场景节点判定（额外任务）：当前节点期待用户做到：{expect}。判断**最后一条用户消息**
  是否大致完成了这个期待（不要求完美措辞，意思到了就算）→ beat_completed: true/false」。

### 4. `schemas/error.py`
- `DetectOutput` + `beat_completed: bool | None = None`。
- `/detect` 的 response_model 从 `ErrorList` 换成新的 `DetectResponse(ErrorList)`
  （+ `beat_completed`），前端同步解析。reviews 仍不外露。

### 5. `services/errors.py`
- `detect_errors(messages, user_id, checklist=None, beat=None)`：beat 传入 build_detect_prompt；
  response_model 选择逻辑不变（checklist 或 beat 任一存在 → DetectOutput）。兜底 beat_completed=None。

### 6. `routers/errors.py`
- 从 `req.script_id + req.beat_index` 解析当前 beat（越界/无脚本 → None），传给 detect_errors；
  响应带 beat_completed。

### 7. `routers/chat.py`
- `build_script_system_prompt(script, req.beat_index)`；
- hsk 小节：`req.hsk_level` 非空时追加一行「## 用户自报水平：HSK {n}（升降档以此为基准档）」
  ——放 chat.py 拼（和 review 小节同层），不塞进 scripts/tutor。

### 8. 前端
- `types`：ChatRequest 相关 payload 类型 + DetectResponse。
- `useChat`：`beatIndex` ref；startScript 归零；两个请求都带 script_id/beat_index/hsk_level；
  detect 回来 `beat_completed === true` 时 +1（不 clamp，越界即收尾模式，由后端语义处理）。
- `lib/hskLevel.ts`（仿 userId.ts）：localStorage 读写。
- `ChatHeader.vue`：HSK 下拉（未设置/1~6）+ 场景横幅加「第 {min(beatIndex+1, N)}/{N} 步」
  （收尾时显示「收尾」）。
- `errorApi.detectErrors` 返回 `{errors, beatCompleted}`；useChat 相应解构。

## 关键取舍

- **指针在前端**：后端无状态原则（和对话历史同一哲学）。代价是恶意客户端可乱报 beat_index——
  本地学习项目无所谓，M7 部署时和 user_id 一起纳入服务端校验。
- **判定搭 detect 便车**：零新增成本；nano 时代不敢这么压任务，mini 在 evals 里判定 12/12，可以信。
- **滞后一轮**：用户完成节点 N 的那条消息发出后，小梅的回复仍按节点 N 演（通常正好是对该节点的回应），
  下一轮才进节点 N+1——体验上反而自然，不是缺陷。
- **收尾不锁死**：收尾模式后用户继续聊，小梅自由发挥（base 人格仍在），不强制退出场景。

## 测试

- scripts：三种 beat_index 形态 + None 兼容逐字断言（用现有 golden 的方式：直接字符串对比关键段）。
- detect prompt：beat=None 逐字一致断言（保护 evals）；带 beat 含 expect 文本。
- 路由：/detect 带 script_id+beat_index → 响应有 beat_completed（monkeypatch detect_errors）；
  /chat/stream 捕获 system 断言含「当前节点」「HSK」且不含第三节点。
- evals 全量回归跑一遍（真实调用，主会话做）。
