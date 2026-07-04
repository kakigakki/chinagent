# M3.1 beat 状态机代码化 + 用户水平档位

## Goal

偿还 M1 刻意留下的技术债（`scripts.py` 模块注释自认「显式 beat 状态机留作后续增强」）：
场景推进从「LLM 每轮读全部导演笔记自己猜进行到第几步」改为「代码管理 beat 指针」。
消除生硬感的结构性根源（重复节点/跳步），同时把场景模式的 prompt 体积砍下来
（实测场景模式输入 ~2500 token，大头是整份脚本笔记）。顺带给升降档接入第一个真实信号：用户自报 HSK 档位。

## Requirements

### R1. beat 指针（前端持有，后端无状态）
- `ChatRequest` 加 `beat_index: int | None`（None = 兼容旧行为/自由聊天）。
- 场景 prompt 只注入**当前节点 + 下一节点**（下一节点仅作衔接预告），不再给全部 beats；
  删除「你要自己根据对话历史判断现在进行到第几步」整段。
- `beat_index >= len(beats)` → 收尾模式（自然收尾 + 简短肯定用户表现，不再有节点任务）。
- 前端 `useChat` 持有 beatIndex：`startScript` 时归零，随每次请求发送。

### R2. 推进判定（搭 detect 便车，不加额外 LLM 调用）
- `/detect` 请求带 `script_id + beat_index` 时，识别 prompt 附「当前节点的期待」，
  让模型顺带判定 `beat_completed: bool`（用户最后一条消息是否完成了该节点的期待）。
- `/detect` 响应加 `beat_completed`（无场景时为 null）；前端收到 true → beatIndex + 1。
- 判定天然滞后一轮（本轮 detect 的结果作用于下一轮的 prompt）——接受，这正是并行架构的代价与简单性来源。

### R3. 用户水平档位（升降档的真实信号，最简版）
- 前端顶部栏加 HSK 档位选择（未设置/HSK1~6），存 localStorage，随两个请求发送
  （`ChatRequest.hsk_level: int | None`，校验 1~6）。
- 后端注入 prompt：「用户自报水平：HSK n」+ 升降档规则引用它作为基准档。
- 自由聊天与场景模式都注入。

### R4. 兼容与可见性
- `beat_index=None` 时 `build_script_system_prompt` 行为与现状完全一致（CLI、旧调用不破坏）。
- ChatHeader 的场景横幅显示进度「第 i/N 步」，让推进肉眼可见（也方便验收）。

## Constraints

- 不引入会话状态存储——指针由前端持有、随请求往返（后端保持无状态）。
- 判定与识别共用一次 LLM 调用（成本不变）；无场景时 detect prompt 与现状逐字一致（评估黄金集不受影响——**跑一遍 evals 确认无回归**）。
- 教材级注释、不引入新依赖、遵守既有分层。

## Acceptance Criteria

- [x] 单测 15 个新增（含两条逐字兼容红线的黄金串断言）；pytest **63 passed** / ruff / npm build 全绿。
- [x] evals 回归：F1 93.3% / 误纠 0% / 判定 12/12——无回归（+0.3pt 属采样抖动）。
- [x] 实测（research/beat-transcript.md）：指针 0→1→2→3→4 每轮精确推进，判定全对，
      收尾模式自然收场；无重复节点、无跳步。
      ✗ **体积目标落空**：prompt 仅 -6%（2682→2520 字符，收尾 -18%）——原假设"大头是节点列表"错误，
      d1 节点仅占 330 字符，大头是静态段（保持角色/升降档）。结构性收益（推进正确性）不受影响；
      若将来要压成本，方向是精简静态段，另立小任务。
- [x] HSK 下拉（localStorage 持久化）+ 场景横幅「第 i/N 步」（越界显示「收尾」）。npm build 通过；浏览器目检留给下次起 dev server。
