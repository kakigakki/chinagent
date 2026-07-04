# M3.5 执行计划

## Step 1：后端
- [ ] 1.1 `uv add pypinyin`；config 加 tts 三项。
- [ ] 1.2 `services/pinyin.py`（先在 REPL 验证 pypinyin 对齐行为再写实现）+ `tests/test_pinyin.py`。
- [ ] 1.3 `services/tts.py`（lru_cache + timeout）+ `schemas/speech.py` + `routers/speech.py` + main 挂载 + `tests/test_tts.py`（monkeypatch，不真调）。
- [ ] 1.4 pytest / ruff。

## Step 2：前端
- [ ] 2.1 `lib/prefs.ts`（pinyinOn / autoRead）+ `composables/useAudio.ts`（缓存/单播/speechSynthesis 兜底）。
- [ ] 2.2 `PinyinText.vue` + MessageBubble / ErrorCard 接入（🔊 + 拼音切换）。
- [ ] 2.3 ChatHeader 开关 + App.vue 自动朗读 watch。
- [ ] 2.4 npm run build。

## Step 3：冒烟 + 目检（主会话）
- [ ] 3.1 真实 /tts 冒烟（模型名验证，404 则退 tts-1）；mp3 存 research/ 人工听。
- [ ] 3.2 /pinyin 真实调用抽查（多音字/中日混排）。
- [ ] 3.3 起 dev server 目检 ruby 排版与按钮（或留给用户，写清）。

## Step 4：收尾
- [ ] ROADMAP M3.5 ✅ + README 同步 + prd 勾验收 + journal + commit + archive。

## 回滚点
纯增量（新端点/新组件），对话主链路零改动；回滚=revert 单 commit。
