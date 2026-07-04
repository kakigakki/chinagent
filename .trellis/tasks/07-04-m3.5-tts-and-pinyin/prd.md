# M3.5 语音输出（TTS）+ 拼音/声调标注

## Goal

让纯文字的小梅长出声音和读音标注（`docs/prd-voice-and-pinyin.md`）：听到小梅说话、
听到纠错的正确读法、随时看到拼音/声调（像 furigana）。本期只做**输出侧**；
发音打分/语音输入是 M6，不碰。学习目标：多模态输出 + provider 抽象的复用。

## Requirements

### R1. TTS provider 层（后端，仿 llm.py 的抽象思路）
- 新模块（如 `app/services/tts.py`）：`synthesize(text) -> bytes`，供应商由配置决定，
  业务代码不感知。首个 provider = OpenAI 语音 API（key 已有）；模型/音色进 `Settings`
  （默认模型 `gpt-4o-mini-tts`，冒烟失败则退 `tts-1`；音色默认值任选一个自然的）。
- 进程内 LRU 缓存（按文本，~256 条）：同一句只合成一次（PRD §7 成本风险的对策）。
- `POST /tts {text}` → mp3 字节（`audio/mpeg`）。text 长度上限（如 300 字）防滥用。

### R2. 拼音标注（后端 + 前端 ruby）
- 新依赖 **pypinyin**（ROADMAP 点名）。`POST /pinyin {text}` → 逐字对齐的 token 列表
  `[{t: "你", p: "nǐ"}, {t: "!", p: null}]`（整句喂给 pypinyin 让它用词库处理多音字；
  非汉字 p=null）。纯函数、无 LLM，单测可全覆盖。
- 前端 `PinyinText` 组件：`<ruby>字<rt>pinyin</rt></ruby>` 渲染；结果按文本缓存（Map）。
- 全局「拼音」开关（localStorage 持久化）：开 → 小梅消息与纠错卡"正确说法"显示注音。
  ※ 简化决定：本期做「一键整句标注」，PRD 里"默认只标难词"的智能挑词延后
  （需要词频/难度数据，超出本期）。

### R3. 朗读（前端）
- 小梅每条回复配朗读按钮；纠错卡的"正确说法"配朗读按钮。
- `useAudio` composable：优先 `POST /tts` 播放；失败（后端没起/无 key）**兜底浏览器
  `speechSynthesis`**（zh-CN 音色）；音频 blob 按文本缓存；同一时刻只播一个（播新的停旧的）。
- 「自动朗读」开关（默认**关**，localStorage）：开启时小梅回复流式结束后自动朗读。
- 点注音字 → 朗读该字（R2 的 ruby 字可点，复用 useAudio）。

## Constraints

- 教材级注释；markdown 渲染路径不受影响（拼音模式只作用于纯文本段，含 markdown 的消息
  拼音模式下降级为原样显示或剥掉标记后注音——选实现简单的，写清楚即可）。
- TTS 走 OpenAI 官方 SDK 的 audio 接口，不引入其它新依赖（pypinyin 除外）。
- evals / 对话 / detect 全链路零改动（本期不碰 LLM 文本路径）。

## Acceptance Criteria

- [x] 拼音单测 10 例全过；真实抽查：银行→háng、一行人→xíng、假名 p=null。
      ※ 已知限度：变调（一/不 的 sandhi）不处理，pypinyin 给词典调——PRD §7 已预设可接受。
- [x] 真实冒烟：gpt-4o-mini-tts + alloy 合成成功（96KB 合法 mp3，research/smoke.mp3 已人耳确认）；
      缓存/422/502/异常不毒化缓存均有单测。
- [x] 前端全接入（🔊 按钮、⚙︎ 设置收纳两开关、PinyinText 防抖 300ms 防流式轰炸）；npm build 通过。
- [x] speechSynthesis 兜底路径实现（无 zh 音色也不抛错）；浏览器实机目检（ruby 排版/兜底/自动朗读）留给下次起 dev server——UI 细节请用户顺手看一眼。
- [x] pytest 80 passed / ruff 全绿；LLM 文本路径零文件触碰（diff 确认），evals 免跑。
