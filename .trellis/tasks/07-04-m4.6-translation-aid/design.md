# M4.6 V1 技术设计

## 关键决定：/segment 一次返回「分词 + 每词拼音」
点词查义（分词 tap）和拼音注音（M3.5 PinyinText 逐字 ruby）本来会打架。解法——
segment 端点顺带出每个词的拼音，前端一次调用即可「词可点 + 词上带 ruby」，两功能共存。

## 后端
- `uv add jieba`（分词标准件；纯 Python）。
- `services/translate.py`：
  - `segment(text) -> list[Token]`：`jieba.lcut(text)`；每 token 含汉字 → 用 pypinyin 出词级带调拼音，
    否则 py=None（标点/外文原样、不可点）。
  - `define_word(word, context) -> WordDef`：拼音复用 `vocab.word_pinyin`；`meaning_ja` 走
    `complete_structured`（detect 档 mini）——**语境义**：prompt 给「词 + 整句 context」，
    要它给"在这句里的意思"（面向日本人、日语、含假名 validator）。
  - `translate_sentence(text) -> str`：`complete_structured`（mini）出日语整句翻译（schema
    `{translation}` + 含假名 validator）。
- `schemas/translate.py`：SegmentReq{text} / SegmentResp{tokens:[{t,py|null}]} /
  DefineReq{word,context} / WordDef{word,pinyin,meaning_ja} / TranslateReq{text} / TranslateResp{translation}。
- `routers/translate.py`：POST /segment、/define、/translate；LLM 失败 → 502（同 /vocab 惯例）。main 挂载。
- **扩 vocab 加词支持 clicked**：AddVocabRequest 加 `source: str="manual"`（Literal clicked|manual|suggested）
  + 可选 `pinyin`/`meaning_ja`；路由 add_vocab：给了 pinyin+meaning 就跳过 LLM 直接用，否则原逻辑。
  clicked 来的词带着 define 已算的 pinyin/meaning 进来，不再走一次 LLM。

## 前端
- `api/translateApi.ts`：segment/define/translate。
- `components/TappableText.vue`（小梅消息的新渲染器）：
  - onMounted/text 变 → `/segment` 拿 tokens（防抖，流式期间别狂调；同 PinyinText 的 300ms）。
  - 渲染：非汉字 token 原样文本；汉字 token = 可点 `<span>`（pinyinOn 时套 `<ruby>字<rt>py</rt>`）。
  - 点词 → `/define`（context=整条消息）→ popover 显示 拼音 + 语境日语义 + 「加入生词本」。
    popover 复用 M4.4 的 popover 手法（**别加常开 display**）；加入调 addVocab(word, source=clicked, pinyin, meaning)。
  - 缓存：segment/define 结果按 key 存 Map，避免重复请求。
- `MessageBubble`：小梅气泡正文改用 TappableText（替代当前"pinyinOn?PinyinText:markdown"分支——
  TappableText 内部已处理 ruby；小梅回复本就纯文本，放弃 markdown 无损）。用户气泡不变。
  加「訳」小折叠按钮 → translateApi.translate → 气泡下方显示日语译文（缓存、可收起、默认收起）。
- 铁律核对：TappableText/翻译产出**只在展示层**，不写进 messages、不进下一轮 payload（useChat 不动）。

## 测试
- test_translate（后端）：segment 分词+汉字带 py/标点 py=None；define/translate monkeypatch complete_structured
  断言形状；扩后的 add_vocab：带 pinyin/meaning 跳过 LLM（monkeypatch fill_word 计数=0）、source=clicked 落库。
- 未动 detect prompt / 不进 chat 上下文 → evals 免跑（报告声明）。

## Out of scope（phase 2）：埋点、日→中假门。
