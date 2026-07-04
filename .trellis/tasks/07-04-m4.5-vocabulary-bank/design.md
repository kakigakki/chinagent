# M4.5 技术设计

> 核心思路：VocabItem 是 StoredError 的「兄弟表」，SRS 部分**完全共用 `services/srs.py` 纯函数**。
> vocab_store 照抄 error_store 的结构（UPSERT/due/mark_reviewed/_apply_srs），chat 回灌照抄 review.py。
> 全程"复用已有件"，这是本里程碑的学习点。

## 1. 模型 `models/vocab.py`
```python
class VocabItem(SQLModel, table=True):
    __tablename__ = "vocab_items"
    __table_args__ = (UniqueConstraint("user_id", "word"),)   # 同词不重收
    id: int | None = Field(default=None, primary_key=True)
    user_id: str = Field(index=True, foreign_key="users.id")
    word: str
    pinyin: str
    meaning_ja: str
    source: str = "manual"          # clicked | manual | suggested
    # SRS 五字段：命名与 StoredError 完全一致 → 直接喂 srs.SrsState
    mastery_state: str = Field(default="to_review")
    ease_factor: float = Field(default=EASE_DEFAULT)   # from srs
    interval_days: float = Field(default=0.0)
    next_review_at: datetime = Field(default_factory=..., index=True)
    added_at: datetime = Field(default_factory=...)
```
db.init_db 已 `SQLModel.metadata.create_all` → import 到即建表（确认 models 被 import）。

## 2. `services/vocab_store.py`（镜像 error_store）
- `add_vocab(session, user_id, word, pinyin, meaning_ja, source="manual") -> VocabItem`：
  UPSERT——查 `(user_id, word)`，有则原样返回（不覆盖用户已学进度），无则用
  `srs.initial_state(now)` 写初始 SRS 后插入。撞唯一约束的并发路径同 error_store（IntegrityError→重查）。
- `list_vocab(session, user_id) -> list[VocabItem]`（按 next_review_at 升序或 added_at 倒序）。
- `delete_vocab(session, user_id, item_id)`（带 user_id 校验，防越权删别人的）。
- `due_vocab(session, user_id, now, limit=2) -> list[VocabItem]`：`next_review_at <= now` 升序取前 N。
- `mark_reviewed(session, user_id, words, now)`：按 word 批量 `_apply_srs(correct=True)`。
- `_apply_srs(row, correct, now)`：StoredError 那份的复制（SrsState↔row 搬运 + srs.schedule）。
  ⚠️ 可考虑把 `_apply_srs` 抽到 srs.py 或一个共用 helper（收 duck-typed 对象），避免两份复制——
  实现时若抽取干净就抽，否则复制+注释标明「与 error_store._apply_srs 同源」。

## 3. schemas `schemas/vocab.py`
- `VocabOut`（from_attributes）：word/pinyin/meaning_ja/source/mastery_state/interval_days/next_review_at/added_at。
- `AddVocabRequest {word}`（1~20 字）；`SuggestRequest {count}`（1~8）；
  `VocabCandidate {word, pinyin, meaning_ja, reason}`；`SuggestResponse {candidates: [...]}`。

## 4. 补词与推荐（services/vocab.py + prompts）
- 补 pinyin：直接用 `services/pinyin.annotate(word)` 拼出（复用 M3.5，零 LLM）。
  ⚠️ pinyin.annotate 返回逐字 token，拼成词读音时用不带调号也行——但生词本要带调，
  用 `pypinyin.pinyin(word, style=TONE)` 直接出词级读音更准（词库消歧）。
- 补 meaning_ja + 推荐：`complete_structured` 出结构化。
  - 手动加词：给 word → 返回 `{pinyin, meaning_ja}`（校验 meaning_ja 含假名，复用 error schema 的 validator 思路）。
  - 推荐：prompt 给「用户 HSK 档位 + 最近对话话题（可选）+ 已有生词避免重复」→ 返回 N 个候选。
- 推荐模型用 detect 档（mini，够用且便宜）。

## 5. 路由 `routers/vocab.py`
- `GET /vocab` → list[VocabOut]。
- `POST /vocab {word}` → 补 pinyin/meaning_ja → add_vocab(source=manual) → VocabOut。
- `DELETE /vocab/{id}` → 204。
- `POST /vocab/suggest {count, hsk_level?}` → SuggestResponse（**只返候选，不落库**）。
- 落库失败隔离（同 /detect 的 try/except 惯例）。

## 6. 回灌 + 判定（R4）
- `prompts/vocab_review.py`：`build_vocab_section(due: list[VocabItem]) -> str`——空则空串；
  非空输出「# 生词复现（内部任务）他最近在学这些词，自然地把话题引过去让他有机会用上：- 词（拼音，日语义）」。
- `routers/chat.py`：**仅自由聊天**（无 script_id）时 `system += build_vocab_section(due_vocab(...))`。
  场景模式不注入（beat/纠错已占满，避免过载）。
- 判定接线（谨慎）：detect 已有 checklist（复习错误点）+ beat 判定。生词判定再加会让 nano/mini 的
  detect 任务变四合一，风险高。**本期决定：先只做"回灌+展示+手动/自然复现"，
  生词的 SRS 前进用一个更省的判定**——detect 已经识别用户消息，可在 vocab 回灌那轮，
  用一个**独立轻量判定**（或复用 detect 的 reviews 机制，把 due_vocab 也塞进 checklist 的思路）。
  实现者评估：若能干净并入 detect 的 reviews（vocab 也是"正确用上了吗"同构）就并入；
  否则本期 SRS 只在"手动标记已复习/删除"时动，自然复现判定留 M5。**跑 run_detect.py 确认无回归是硬门槛。**

## 7. 前端
- `types`：VocabOut / VocabCandidate。`api/vocabApi.ts`：list/add/delete/suggest。
- `components/vocab/VocabPanel.vue`：分组列表（MASTERY_ORDER 复用）+ 手动加词 input + 「让小梅推荐」
  按钮（候选浮层，勾选调 add）。每行 PinyinText（词+拼音 ruby）+ meaning_ja + BaseBadge(掌握度) + 🔊 + 删除。
- `ChatHeader`：加「生词本」入口 emit；`App.vue`：vocabOpen 与 pickerOpen/weaknessOpen 三者互斥
  （现在是二互斥，扩成三）。打开时拉 /vocab。
- 视觉：便签/纸感 tokens；和弱点面板区分——弱点=蜂蜜黄"老师批改"，生词=抹茶绿"要学的新词"（用 accent 区分）。

## 8. 测试
- `test_vocab_store.py`：add→list、重复词不重收、delete 越权拦截、due 过滤/排序/limit、
  mark_reviewed 后 SRS 字段符合 srs.schedule(correct=True)、初始态=initial_state。
- `test_vocab_review.py`：build_vocab_section 空/非空；chat 自由聊天注入、场景模式**不**注入。
- 推荐/补词路由：monkeypatch complete_structured，断言落库与"只返候选不落库"。

## 9. 风险/回滚
- 新表新路由新组件，纯增量；旧库无需迁移（新表 create_all 自动建）。
- detect 若被动 → run_detect.py 回归门槛。
- 前端三面板互斥：确认 M4.4 那个 out-in Transition 已撤（已撤），VocabPanel 直接 v-else-if 挂上不会重蹈覆辙。
