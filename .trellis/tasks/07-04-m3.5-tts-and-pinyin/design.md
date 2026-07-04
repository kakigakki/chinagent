# M3.5 技术设计

## 后端

### 1. 配置（core/config.py）
```
tts_provider: str = "openai"            # ↔ TTS_PROVIDER（现在只有 openai，字段先立着=provider 抽象的钩子）
chinagent_tts_model: str | None = None  # ↔ CHINAGENT_TTS_MODEL
chinagent_tts_voice: str | None = None  # ↔ CHINAGENT_TTS_VOICE
@property tts_model  → 默认 "gpt-4o-mini-tts"（冒烟不通就退 "tts-1"，注释写明退路）
@property tts_voice  → 默认 "alloy"
```

### 2. `services/tts.py`
- `synthesize(text: str) -> bytes`：按 provider 分发（现在只有 `_synthesize_openai`）。
- OpenAI 路径：`client.audio.speech.create(model, voice, input=text)` → `.content` bytes（mp3）。
  客户端惰性初始化 + `timeout=_TIMEOUT`（同 llm/client.py 惯例）；**不走 Langfuse**（非 LLM 调用）。
- 缓存：`@functools.lru_cache(maxsize=256)` 直接套在内部合成函数上（text→bytes；
  bytes 可哈希返回值没问题，text 是唯一参数）。教材注释讲清 lru_cache。

### 3. `services/pinyin.py`
- `annotate(text: str) -> list[PinyinToken]`：
  `pypinyin.pinyin(text, style=Style.TONE, errors=lambda x: [[c] for c in x] 或 手动对齐)`。
  注意对齐策略：pypinyin 对非汉字的返回需要规整——最稳做法：先
  `pinyin(text, style=Style.TONE)` 拿全文结果（它内部按词库处理多音字），
  再逐字对齐：汉字（`一-鿿`）取对应读音、非汉字 p=None。
  若 pypinyin 返回数与字符数不齐（罕见），逐字降级 `lazy_pinyin` 兜底——实现时先验证行为再定。
- `PinyinToken(BaseModel)`: `t: str`（单字符）+ `p: str | None`。

### 4. 路由 `routers/speech.py`（一个文件装两个端点，main.py 挂载）
- `POST /tts`：`TtsRequest(text: str, max_length=300, min_length=1)` →
  `Response(content=bytes, media_type="audio/mpeg")`。合成异常 → 502 + 简短 detail
  （前端据此走 speechSynthesis 兜底）。
- `POST /pinyin`：`PinyinRequest(text, max_length=2000)` → `{tokens: [...]}`。
- schemas 放 `schemas/speech.py`。

## 前端

### 5. `composables/useAudio.ts`
- `speak(text)`：cache Map<text, objectURL> → 命中直接播；未命中 fetch `/tts`（apiFetch，
  拿 blob）→ objectURL → `new Audio(url).play()`。fetch 失败/非 2xx → `speechSynthesis`
  兜底（`SpeechSynthesisUtterance`，`lang='zh-CN'`）。
- 全局单播：模块级持有 current Audio，speak 新的先 `pause()` 旧的；`speaking` ref（当前文本）
  供按钮显示状态。stop() 导出。
- 偏好：`lib/prefs.ts`（或并入现有 lib 风格）——`pinyinOn` / `autoRead` 两个 localStorage 布尔，
  导出 ref + setter（仿 hskLevel.ts）。

### 6. `components/PinyinText.vue`
- props: `text: string`。onMounted / text 变化时查模块级缓存，未命中 POST /pinyin。
- 渲染：`v-for` token → 汉字且有 p → `<ruby class="cursor-pointer" @click="speak(t)">{{t}}<rt>{{p}}</rt></ruby>`；
  其余原样文本。加载中先显示纯文本（不闪断行）。
- markdown 消息的处理（Constraints 里的"选简单的"）：MessageBubble 在**拼音开关开启时**
  用 `PinyinText`（喂原始 content，即放弃 markdown 渲染）；关闭时维持现有 renderMarkdown。
  小梅的回复几乎是纯口语文本（M2.9 后 prompt 禁了加粗/列表），实际损失≈0，注释说明。

### 7. 接入点
- `MessageBubble.vue`：assistant 气泡右下角 🔊 按钮（hover 显示或常驻小图标，与现有样式协调）；
  拼音开关开启时正文换 `PinyinText`。
- `ErrorCard.vue`：correction 旁 🔊；拼音开启时 correction 用 `PinyinText`。
- `ChatHeader.vue`：两个小开关「拼音」「自动朗读」（与 HSK 下拉同区域，注意别挤爆——
  可收进一个「⚙︎」popover，实现者按现有 header 布局定，保持简洁）。
- 自动朗读：`App.vue` watch `isLoading` false 沿 + autoRead 开 + 最后一条是非空 assistant
  → `speak(该内容)`。场景种子开场同样适用（也是 assistant 回复）。

## 测试

- `tests/test_pinyin.py`：你好对齐/标点 null/「银行」多音字/空串与纯 ASCII/中日混排（假名 p=null）。
- `tests/test_tts.py`：monkeypatch `_synthesize_openai` 计数——`/tts` 两次同文本只合成一次
  （缓存命中）；超长 text → 422；合成抛异常 → 502。
- 真实冒烟（主会话）：合成「你好，我是小梅」验证字节头是 mp3（`ID3`/`0xFFFB`）+ 播放文件落
  research/ 供人工听。

## 风险与退路

- `gpt-4o-mini-tts` 模型名若 404 → 退 `tts-1`（配置默认值一处改）。
- pypinyin 对齐边界（emoji、组合字符）→ 单测覆盖 + 非汉字一律 p=null 的保守策略。
- ruby 在窄气泡里换行难看 → rt 字号 0.6em + line-height 调大，实现者自己起 dev server 目检一次。
