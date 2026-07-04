# M3.1 执行计划

## Step 1：后端（schemas → scripts → detect → 路由，一气呵成）
- [ ] 1.1 `schemas/chat.py`：beat_index / hsk_level 字段 + 校验。
- [ ] 1.2 `services/scripts.py`：build_script_system_prompt 三形态（None 兼容 / 当前+下一 / 收尾）。
- [ ] 1.3 `prompts/detect.py` + `schemas/error.py` + `services/errors.py`：节点判定小节、
      DetectOutput.beat_completed、DetectResponse。
- [ ] 1.4 `routers/errors.py` / `routers/chat.py`：beat 解析、响应透传、HSK 小节。
- [ ] 1.5 单测（见 design 测试节）；pytest / ruff 全绿。

## Step 2：前端
- [ ] 2.1 types / errorApi（DetectResponse）/ lib/hskLevel.ts。
- [ ] 2.2 useChat：beatIndex 生命周期 + 两个 payload 扩展 + beat_completed 处理。
- [ ] 2.3 ChatHeader：HSK 下拉 + 「第 i/N 步」进度；App.vue 接线。
- [ ] 2.4 npm run build。

## Step 3：回归 + 实测（主会话）
- [ ] 3.1 evals 全量回归（detect prompt 无场景路径必须逐字未变 → 期望指标持平）。
- [ ] 3.2 实测脚本（research/）：便利店 d1 场景 5 轮真实对话，模拟前端指针推进；
      记录每轮 beat_index、beat_completed、输入 token；对比基线 ~2500 token。
- [ ] 3.3 transcript 与 token 对比存 research/。

## Step 4：收尾
- [ ] 4.1 ROADMAP M3.1 → ✅（附实测数字）；README 同步；prd 勾验收。
- [ ] 4.2 journal + commit（后端/前端可合一个 commit，含测试）+ archive。

## 回滚点
- beat_index=None 全兼容 → 任何时刻可以只回滚前端（不发 beat_index 即回到旧行为）。
