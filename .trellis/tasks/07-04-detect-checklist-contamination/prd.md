# detect 清単汚染バグ修正（復習項目が誤検出を製造する）

## Goal

実測で発覚：待復現清単が errors を汚染（①清単の正確説法を事実要求として新発言に誤適用②最終メッセージ外の歴史エラーを再報告）。prompt 約束+コード硬防線（original が最終メッセージに不在なら破棄）+黄金集に実戦案例追加で三層修正。

## Requirements

实测截图确诊的两个症状，同一根源=待复现清单污染 errors：
- 症状1：清单里的「正确说法」被当成事实要求，对用户语言上没错的新发言（「第一次来中国」）制造误纠
  （纠错卡日语解释出现「復習項目では…の形が必要」= 铁证）。上游毒源：更早一次误纠
  （「我是第二次来中国」被吹毛求疵地报 grammar）落库后循环回灌。
- 症状2：清单点到期后，模型把**历史消息**里的旧错重报（用户说「不方便」却弹出「工作里的安排」卡）
  ——违反"只分析最后一条"。

三层修复：
- R1 代码硬防线（routers/errors.py）：predicted.original 不是**最后一条用户消息**的子串 → 丢弃该条
  （规范化空白后比对；丢弃记日志）。确定性杜绝症状2。
- R2 prompt 约束（detect.py 清单小节）：清单只服务 reviews 判定，**绝不因清单新增 errors**；
  清单关乎语言形式不关乎事实内容（用户这次说的事实和上次场景无关）；errors 永远只来自最后一条消息。
- R3 评估锁住：golden_review 加 2 条实战复刻案例（清单+无关消息→not_attempted 且不得制造 recurrence）；
  golden.jsonl 加负例「我是第二次来中国。」（毒源本身）。全量回归无退步。
- R4 数据清毒：开发库里由该误纠产生的毒行（第一/第二次来中国 相关）删除，合法行（工作上的安排）保留。

## Acceptance Criteria

- [x] 新增 3 案例（neg-13 毒源 / rv-13、rv-14 实战复刻，rv 支持 history 字段）全 PASS；
      全量回归：F1 91.3%（正常抖动区 88~93）、误纠 0/18、判定 14/14。
      ※ 过程记录：小样本沙箱没能复现实战污染（实战需要 beat 小节+长上下文叠加）——
      但截图证据（日语解释引用「復習項目」）足以定罪；rv-13/14 留作回归哨兵。
      ※ 又一次跷跷板：追加"只看最后一条"的判定约束反而让 rv-10 翻车，已撤回（两轮上限）。
- [x] test_stale_error_guard.py 3 个（历史旧账丢弃/空白容错/detect_errors 集成）；共 66 passed。
- [x] 开发库 7 行 → 2 行：删毒行 2（第几次来中国系）+ demo 用户垃圾 3；「工作上的安排」虚增计数 2→1；合法行全保留。
- [x] pytest 66 passed / ruff 全绿。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
