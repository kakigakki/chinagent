# M4.6 V1 执行计划
## Step 1 后端（dispatch）
- [ ] uv add jieba；services/translate.py（segment/define_word/translate_sentence）+ prompts。
- [ ] schemas/translate.py + routers/translate.py（/segment /define /translate）+ main 挂载。
- [ ] 扩 AddVocabRequest(source/pinyin/meaning_ja) + add_vocab 路由跳过 LLM 分支。
- [ ] tests；ruff+pytest 绿。
## Step 2 前端
- [ ] translateApi.ts；TappableText.vue（分词 tap + ruby 共存 + define popover + 加入生词本 clicked）。
- [ ] MessageBubble 用 TappableText + 「訳」折叠翻译。npm build。
## Step 3 收尾
- [ ] 实测点词/翻译（research/）；对照验收；commit；journal。铁律核对不进对话上下文。
