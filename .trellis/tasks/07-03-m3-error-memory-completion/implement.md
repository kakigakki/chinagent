# M3 收尾 执行计划

> 顺序：先后端数据层 → 判定/回灌 → 前端面板 → 实测闭环。设计细节全部在 design.md，此处只列步骤。

## Step 1：error_store + srs 接线（数据层）

- [ ] 1.1 `error_store.py`：`due_errors()` / `_apply_srs()` / `mark_reviewed()`；复犯路径调 `_apply_srs(correct=False)`。
- [ ] 1.2 测试 `tests/test_error_store.py` 追加：due 过滤/排序/limit；复犯后四个 SRS 字段符合 srs.schedule(correct=False)；mark_reviewed 后符合 correct=True；未到期不被捞出。
- [ ] 验证：`uv run pytest`。

## Step 2：detect 判定（答对回写）

- [ ] 2.1 `schemas/error.py`：`ReviewOutcome` + `DetectOutput`。
- [ ] 2.2 `prompts/detect.py`：`build_detect_prompt(checklist)`。
- [ ] 2.3 `services/errors.py`：`detect_errors(..., checklist)` 双路径（空清单=ErrorList 老路径）。
- [ ] 2.4 `routers/errors.py` `/detect`：查 due → 带清单识别 → 落库 → 剔除再犯后 mark_reviewed。
- [ ] 2.5 测试：monkeypatch `detect_errors` 返回固定 DetectOutput——①used_correctly → 该行升级；②同轮既 used_correctly 又再犯同点 → 以再犯为准降级；③item 越界 → 忽略不炸。
- [ ] 验证：`uv run pytest`。

## Step 3：chat 回灌（体验核心）

- [ ] 3.1 `prompts/review.py`：`build_review_section(due)`。
- [ ] 3.2 `routers/chat.py`：session 依赖 + 显式组装 system（自由/场景两模式）+ 追加回灌小节。
- [ ] 3.3 测试：TestClient + monkeypatch stream_reply 捕获 system——①有到期项时 system 含「薄弱点复现」与对应 correction；②无到期项时 system 与原版完全一致；③场景模式下小节拼在场景提示词后。
- [ ] 验证：`uv run pytest`。

## Step 4：弱点仪表盘（前端）

- [ ] 4.1 `schemas/error.py` `StoredErrorOut` + `routers/errors.py` GET /errors 换形状。
- [ ] 4.2 前端：types / errorApi 更新；`WeaknessPanel.vue` 新建；`ChatHeader.vue` 加入口按钮；`App.vue` 编排（与 ScriptPicker 互斥）。
- [ ] 验证：`npm run build`；起 dev 手动看一眼渲染。

## Step 5：实测闭环 + 收尾

- [ ] 5.1 实测脚本（research/，仿 M2.9 的 baseline_chat.py）：
      会话A 故意犯错（量词/假朋友）→ 确认落库&到期 → 会话B（全新历史）观察小梅是否自然引向该点 →
      故意答对 → 查库确认升级；再犯 → 确认降级。transcript 存 research/。
- [ ] 5.2 全量检查：pytest / ruff / npm build。对照 prd.md 验收标准逐条勾。
- [ ] 5.3 ROADMAP M3 状态 → ✅（M3-c/d 勘误注释更新）；README 表同步；journal；commit。

## 回滚点

- Step 1-3 各自独立 commit；Step 4（前端+/errors 形状）单独 commit。
- 只回滚 Step 2 保留 Step 3 = 只回灌不判定（体验仍成立，SRS 只降不升）——设计上允许。
