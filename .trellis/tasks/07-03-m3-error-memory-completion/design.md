# M3 收尾 技术设计

## 数据流总览

```
用户发消息
 ├─ POST /chat/stream ──> due_errors(user, ≤3) ──> 注入 system「薄弱点复现」──> 小梅自然再考
 └─ POST /detect ───────> due_errors(user, ≤3) ──> detect prompt 附「待复现清单」
                            └─> LLM 返回 DetectOutput{errors, reviews}
                                  ├─ errors  → save_errors：新点=初始SRS（立即到期）；
                                  │            复犯=count+1 且 schedule(correct=False)
                                  └─ reviews → used_correctly 且本轮未再犯同点
                                               → schedule(correct=True)
```

到期即回灌 → 被考 → 答对推远 / 再犯拉近 → 下次到期再回灌。闭环全部由 `next_review_at` 驱动，
不需要新增任何"会话状态"。/chat 与 /detect 并行、各查一次 due（同轮两次读允许轻微不一致，无害）。

## 模块改动

### 1. `services/error_store.py`（新增两个函数 + 复犯路径接线）
- `due_errors(session, user_id, now, limit=3) -> list[StoredError]`
  ：`next_review_at <= now` 按 `next_review_at` 升序取前 limit 条。
- `_apply_srs(row, correct, now)`：StoredError ↔ SrsState 的搬运工——组装 SrsState、
  调 `srs.schedule()`、把四个字段写回 row。（srs.py 保持纯函数不动）
- `_upsert_error` 复犯分支：累计 count 之后调 `_apply_srs(existing, correct=False, now)`。
- `mark_reviewed(session, user_id, dedup_keys: list[str], now)`：按 key 批量
  `_apply_srs(row, correct=True, now)`。调用方（router）负责先剔除本轮再犯的 key。

### 2. `schemas/error.py`（detect 输出扩展）
- `ReviewOutcome(BaseModel)`：`item: int`（清单序号，从 1 起）+
  `outcome: Literal["used_correctly", "not_attempted"]`。
  不设 "wrong_again" 值——再犯已由 errors 列表表达，两处表达同一事实必然漂移。
- `DetectOutput(ErrorList)`：加 `reviews: list[ReviewOutcome] = []`。
  继承 ErrorList → `/detect` 的 response_model 仍是 ErrorList，前端零改动（多余字段被过滤）。

### 3. `prompts/detect.py`（静态 prompt → 组装函数）
- 保留 `ERROR_DETECT_PROMPT` 主体；新增
  `build_detect_prompt(checklist: list[StoredError]) -> str`：清单为空原样返回；
  非空则追加「# 待复现清单」小节：编号 + 该点的 correction/type，并说明判定规则——
  只判断**最后一条用户消息**；正确使用了第 N 点 → reviews 加 `{item:N, outcome:"used_correctly"}`；
  消息根本没涉及该点 → `not_attempted`（**不要硬凑**）；又用错了 → 照常写进 errors，不进 reviews。

### 4. `prompts/tutor.py` 或新建 `prompts/review.py`（回灌小节组装）
- `build_review_section(due: list[StoredError]) -> str`：空清单返回 ""；否则输出：

  ```
  # 薄弱点复现（内部任务，绝不能向用户明说）
  他之前犯过这些错，现在到了该"不动声色再考一次"的时机。在接下来的对话里
  自然地制造让他再用这些点的机会（把话题引过去/问一个会用到该说法的问题）：
  - 他曾把「{correction}」说成「{original}」（{type}，犯过 {occurrence_count} 次）
  ```
- 放独立文件 `prompts/review.py`（它依赖 StoredError，塞进 tutor.py 会让"纯人格"文件沾上数据库类型）。

### 5. `routers/chat.py`（注入）
- 加 `session: Session = Depends(get_session)`。
- system 的组装从"None 则由 client 兜底"改为**路由层显式组装**：
  `base = build_script_system_prompt(script) if script else TUTOR_SYSTEM_PROMPT`，
  `system = base + build_review_section(due)`。
  （原来 None→client 里兜底 TUTOR_SYSTEM_PROMPT 的路径保留不删，CLI 还在用。）

### 6. `routers/errors.py`（判定回写 + 仪表盘数据）
- `/detect`：查 due → `detect_errors(msgs, user_id, checklist=due)` → 落库 errors →
  `correct_keys = [due[r.item-1].dedup_key for r in reviews if used_correctly and item 合法]`
  再剔除本轮 errors 的 dedup_key（识别为准）→ `mark_reviewed(...)`。
  SRS 回写与落库同属"顺手存档"，包进已有的 try/except。
- `GET /errors`：response_model 换成新的 `StoredErrorOut`（schemas 新增，含 SRS 字段），
  直接 `model_validate(row)` 映射。

### 7. `services/errors.py`
- `detect_errors(messages, user_id, checklist=None) -> DetectOutput`：
  prompt 用 `build_detect_prompt(checklist)`，response_model 按 checklist 有无选
  `DetectOutput` / `ErrorList`（空清单时不给 nano 加"必须输出 reviews 字段"的负担，
  兜底也各自对应）。返回统一包装成 DetectOutput。

### 8. 前端
- `types/index.ts`：`StoredErrorOut`（对齐后端新 schema）；`errorApi.fetchMyErrors` 返回类型更新。
- 新组件 `components/error/WeaknessPanel.vue`：接收 rows，按
  to_review → learning → mastered 分组渲染；行 = 类型徽章（复用 BaseBadge/errorTypes 常量）+
  original→correction + ×N + 下次复习相对时间。空状态插槽。
- `App.vue`：顶部栏加「弱点」按钮（ChatHeader 加 emit），面板与 ScriptPicker 同级互斥切换，
  打开时拉 `/errors`。

## 关键取舍

- **答对判定挂在 detect 调用上而不是单独一次 LLM 调用**：省一次调用成本；nano 的负担可控
  （清单 ≤3 条、二值判定）。风险是判定精度一般——可接受，M4 evals 再度量。
- **not_attempted 不动状态**：避免"没考到却被降级/升级"的噪声。
- **以错误识别为准**解决 correct/again 冲突：识别列表是更强的证据（有 original 片段）。
- **时区**：库里 datetime 均为 UTC（M2.5 起），`now` 统一 `datetime.now(UTC)` 传入，
  与 srs.py 纯函数签名一致。SQLite 存的是 naive UTC——比较前用 error_store 现成惯例处理。

## 兼容性 / 回滚

- `/detect` 响应形状不变（DetectOutput 继承 ErrorList）；`/errors` 形状变化但此前无 UI 消费者。
- 旧库无需迁移：SRS 字段 M2.5/M3-b 就在表上，默认值即初始状态。
- 单 commit 可整体 revert；回灌与判定互相独立（只上回灌不上判定也能跑，反之亦然）。
