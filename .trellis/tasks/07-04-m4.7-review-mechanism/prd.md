# M4.7 复习机制完善·第一期：反复轰炸修复 + 可靠推进

## Goal

解决用户实测痛点：「同一个弱点/生词每个 session 都被小梅反复问，答了也不消失，很烦」。
根因是错误记忆的复习闭环**有但漏**（详见 `docs/ROADMAP.md` M4.7 节）。本期把**止痛的机制**做掉，
让同一个点不再每 session 都冒、且用户有确定的手段让它前进/退休。集中复习模式与生词自然判定留 phase 2。

## Requirements

### R1. 冷却 / 防轰炸（最解烦的一条）
- StoredError / VocabItem 加 `last_surfaced_at: datetime | None`（首次为 None）。
- 「到期」的定义收紧为：`next_review_at <= now` **且**（`last_surfaced_at` 为空 或 距今 > 冷却期）。
  冷却期常量（如 20h）——一个点一天最多被考一次，杜绝每 session 轰炸。
- 浮现即记：chat 注入到期点时，把这批点的 `last_surfaced_at` 置为 now（surfaced_count +1，见 R4）。
  错误在 `/chat/stream` 注入处记；生词在自由聊天注入处记。

### R2. 新点不立即到期
- `srs.initial_state(now)` 的 `next_review_at` 从「now」改成「now + 初始延迟」（如 +4h）。
  新犯的错/新加的词不再在同一 session 下一条就被追问；下个 session 才进复习。
- 影响错误与生词（共用 initial_state）——两边都受益。更新相关单测。

### R3. 错误也加手动「我会了」逃生阀
- `WeaknessPanel` 每行加「✓ 我会了」按钮（复用生词本刚做的交互）——点了 = 自评掌握，
  走 `error_store.mark_reviewed`（schedule correct=True）前进。
- 后端加 `POST /errors/{id}/reviewed`（仿 `/vocab/{id}/reviewed`，越权 404）。
- 已掌握（mastered）的行不显示该按钮。

### R4. 被浮现 K 次仍没判「用对」→ 温和推进（防"问了也白问"死循环）
- 加 `surfaced_count: int = 0`；每次浮现 +1。
- 当一个 `to_review` 点 `surfaced_count >= K`（如 3）却始终没被判 `used_correctly`，
  也**温和前进一档**（避免它永远卡 to_review、每冷却期都来）。实现放在浮现时判断或调度时——design 定。

## Constraints

- SRS 调度只用/扩 `srs.py`，错误与生词共用同一套（延续 M4.5 的 apply_to_row 复用）。
- 新增列：SQLite 现有 dev 库不支持 ALTER 加列——按项目先例**删库重建**（数据不重要，commit 里注明）。
- 后端教材级注释；前端遵守 CLAUDE.md 原子 CSS 优先。
- 不碰 detect 的黄金集 prompt（本期不动 detect 判定逻辑）；evals 免跑。
- **明确不做（phase 2）**：集中复习模式 UI/接口、生词的自然复现自动判定。

## Acceptance Criteria

- [x] 同一个到期点在冷却期内（<20h）不再被重复浮现——单测：两次 due 查询间隔 <冷却期，第二次不含它。
- [x] 新犯的错/新加的词当前 session 不立即到期（initial_state next_review_at = now+延迟）——单测。
- [x] 弱点面板能「我会了」→ 该错误 SRS 前进、换组；`POST /errors/{id}/reviewed` 越权 404——单测。
- [x] 浮现 K 次仍未判用对的点会温和前进（不再永远 to_review）——单测。
- [x] `uv run pytest` / `ruff` / 前端 `npm run build` 全绿；后端 detect evals 不受影响（未动其 prompt）。
- [x] 实测（research/cooldown-demo.md，DB层）：考过一次后 5h 内新 session 不再注入该点，detect 仍能判，之前"每次都问"的点不再每次冒（transcript/说明存 research/）。
