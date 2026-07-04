# M4.7·一期 技术设计

## 调优常量（放 srs.py，和别的 SRS 旋钮一起）
- `SURFACE_COOLDOWN_HOURS = 20`（同一点两次浮现的最小间隔——防每 session 轰炸）
- `INITIAL_DELAY_HOURS = 4`（新点初始延迟，不立即到期）
- `OVEREXPOSED_K = 3`（浮现这么多次仍没被判用对 → 温和推进，别永远卡 to_review）

## 表字段（StoredError + VocabItem 各加两列）
- `last_surfaced_at: datetime | None = None`（最近一次被小梅"考"的时间；None=从没考过）
- `surfaced_count: int = 0`（累计被考次数）
- ⚠️ SQLite 不支持 ALTER 加列：删 `backend/chinagent.db` 让 init_db 重建（数据不重要，commit 注明）。

## R2 初始不立即到期
`srs.initial_state(now)`：`next_review_at = now + timedelta(hours=INITIAL_DELAY_HOURS)`。
错误与生词共用 → 两边都不再"犯了/加了下一条就被追问"。更新 test_srs 里对 initial_state 的断言。

## R1 冷却 + R4 K 次推进（核心，注意并发）

**关键约束：`/chat/stream`（注入）和 `/detect`（判定）是并行请求，别让"记录浮现"制造竞态。**
方案——**浮现的记录只在 chat 做，detect 判定不看冷却**：

- `due_errors(session, uid, now, limit, respect_cooldown=True)`：
  `next_review_at <= now` **且**（`last_surfaced_at IS NULL` 或 `last_surfaced_at <= now - COOLDOWN`）。
  chat 注入用 `respect_cooldown=True`；detect 判定用 `respect_cooldown=False`（判定不受冷却影响——
  这样 chat 刚把某点标记浮现，detect 仍能判它这轮用对没，不会因冷却被排除）。
- `record_surfaced(session, uid, dedup_keys, now)`（新）：把这批点 `last_surfaced_at = now`、
  `surfaced_count += 1`；顺带 **R4**：其中 `mastery_state == to_review` 且 `surfaced_count >= K`
  的点，调 `srs.apply_to_row(correct=True)` 温和推进一档（考够 K 次还没自然用对，让它别再天天来）。
- **chat.py**：算完 due（errors 用 respect_cooldown=True）→ **注入前先 `record_surfaced` 这批点**
  （一次同步 DB 写，很快）。生词同理：自由聊天注入 `due_vocab`（也加 respect_cooldown）后 record_surfaced。
- **detect（errors.py）**：判定清单改用 `due_errors(respect_cooldown=False)`；**不**记录浮现
  （chat 已记，避免双计）。`mark_reviewed`（used_correctly）逻辑不变。
- 效果：一个点在一个 session 里最多被 chat 注入一次（首条消息注入即进冷却，同 session 后续消息的
  due 查询把它滤掉），且此后 COOLDOWN 内不再浮现；跨够冷却期才会按 SRS 再来。

## R3 错误手动「我会了」
- `error_store.mark_reviewed_by_id(session, uid, item_id, now)`（仿 vocab_store 的同名函数：
  按 id 找该用户的行 → `srs.apply_to_row(correct=True)` → 返回行/None）。
- `POST /errors/{item_id}/reviewed`（routers/errors.py）→ 200 StoredErrorOut / 越权 404。
- 前端 `WeaknessPanel`：每行加「✓ 我会了」按钮（复用 VocabPanel 的 `remembered-btn` 交互，
  mastered 不显示）；`errorApi.reviewError(id)`；点击后 emit 让父组件重拉 /errors。

## due_vocab 同步
- `due_vocab` 加 `respect_cooldown=True`（chat 自由聊天注入用）；VocabItem 加同样两列；
  chat 注入生词后 record_surfaced（vocab_store 版）。生词没有 detect 判定，不涉及并发。

## 测试
- test_srs：initial_state next_review_at == now + INITIAL_DELAY。
- test_error_store：冷却过滤（刚 surfaced 的点在冷却期内不再被 due 捞出；detect 用的
  respect_cooldown=False 仍能捞）；record_surfaced 加计数/置时间；surfaced_count 达 K 且 to_review → 推进；
  mark_reviewed_by_id 推进 + 越权 None。
- test_vocab_store：due_vocab 冷却过滤同理。
- 路由：POST /errors/{id}/reviewed（monkeypatch 或真库）。
- **不碰 detect prompt → evals 免跑**（在报告里声明未动 build_detect_prompt）。

## 明确不做（phase 2）
集中复习模式（出题→答→打分 UI/接口）；生词自然复现的自动判定。
