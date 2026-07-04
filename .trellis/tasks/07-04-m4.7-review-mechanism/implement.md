# M4.7·一期 执行计划
## Step 1：SRS 常量 + initial_state 延迟
- [ ] srs.py 加 SURFACE_COOLDOWN_HOURS/INITIAL_DELAY_HOURS/OVEREXPOSED_K；initial_state 加初始延迟。
- [ ] test_srs 断言更新。
## Step 2：表字段 + 冷却查询 + 浮现记录（errors & vocab）
- [ ] models：StoredError/VocabItem 各加 last_surfaced_at / surfaced_count。删 dev 库重建。
- [ ] error_store：due_errors 加 respect_cooldown；record_surfaced（含 K 推进）；mark_reviewed_by_id。
- [ ] vocab_store：due_vocab 加 respect_cooldown；record_surfaced 版。
- [ ] tests：冷却过滤/记录/K 推进/mark_reviewed_by_id 越权。
## Step 3：路由接线
- [ ] chat.py：due 用 respect_cooldown=True，注入前 record_surfaced（errors + 自由聊天 vocab）。
- [ ] errors.py：detect 判定清单改 respect_cooldown=False（不记录浮现）；新增 POST /errors/{id}/reviewed。
- [ ] tests：/errors/{id}/reviewed。
## Step 4：前端
- [ ] WeaknessPanel 加「✓ 我会了」（mastered 不显示，复用 remembered-btn 交互）；errorApi.reviewError；emit 刷新。
- [ ] npm build。
## Step 5：收尾
- [ ] pytest/ruff/build 全绿；未动 detect prompt（evals 免跑）声明。research/ 记实测。commit。
