# 自動朗読を既定オン + 音声と同時に文字表示

## Goal

autoRead 既定オン化。オン時は流式文字を隠し、TTS 音声の再生開始と同時に文字を表示（真人が話す感覚）。失敗/タイムアウト/autoplay 拒否時は文字を人質にしない即時表示のフォールバック必須。

## Requirements

### R1. 自动朗读默认开启
- `lib/prefs.ts` 的 autoRead 默认值 false → true（localStorage 里已有显式值则尊重用户选择）。

### R2. 音声同步显示（autoRead 开启时）
- 流式期间 assistant 气泡**不显示**逐字文本，显示"正在说话"打字指示器（三点动画之类，随现有样式）。
- SSE 完成（[DONE]）→ 拉 TTS → **音频真正开始播放的瞬间**才显示全文（文字和声音同时出现）。
- autoRead 关闭时维持现状（打字机流式）。手动 🔊 行为不变。

### R4. emoji 不念出来（追加需求，同任务收编）
- TTS 前剥离非语音字符（emoji 本体/变体选择符/零宽连接符/国旗对），前端后端各一道；
  剥离后的文本作为缓存键（emoji 不同的同句共用缓存）；纯 emoji 消息静默跳过朗读。

### R3. 文字绝不被扣成人质（fallback 全家桶）
- TTS 请求失败 → 立即显示文字 + 走 speechSynthesis 兜底（utterance 开始时机不苛求）。
- [DONE] 后等待超过 8 秒 → 立即显示文字（音频到了再响，不同步就不同步了）。
- 浏览器 autoplay 策略拒绝 play() → 立即显示文字，静默放弃这次自动朗读（不弹错）。
- SSE 中途 error 事件 → 立即显示已收到的部分文字（现有 error 横幅照旧）。
- 等待期间用户切走场景/关闭 autoRead → 立即显示。

## Acceptance Criteria

- [x] autoRead 默认开；localStorage 已有显式偏好者不被覆盖（读取区分"没存过"和"存了false"）。
- [x] 开启时：三点动画指示器 → audio.play() resolve 瞬间 reveal；关闭时打字机照旧；自动朗读触发点从 App.vue watch 迁进 runStream（时机精确化）。
- [x] R3 五条 fallback 全部落地（TTS失败/8秒保险丝/autoplay拒绝/SSE error/切场景或关开关），代码路径逐条 review；连发消息打断旧等待的边界也验证过。浏览器实测清单已写给用户。
- [x] npm build 通过。
- [x] R4 emoji 剥离：前后端双层 + 缓存归一 + 纯表情502/跳过；实测「你好呀😄✨🎉」→「你好呀」。
      测试 82→84；顺手修复测试隐患：本地 .env=azure 时旧测试会真调 Azure API，fixture 已钉死 provider。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
