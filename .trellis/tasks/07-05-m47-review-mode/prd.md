# M4.7二期B：翻卡复习模式(翻卡+盖章)

## Goal

专门的翻卡复习浮层:选复习量少5/中10/大全部(上限30)→POST /review/start捞到期(弱点+生词合并、最过期优先、放宽cooldown)批量出题→翻手写便签卡答题→POST /review/grade独立判官判分,对了盖红章+mark_reviewed(SRS进档)+飞卡,错了给正确说法+跳过(SRS不动)→清完集章式庆祝。顶栏/菜单加复习入口+到期数徽章(GET /review/summary)。被动注入照留。翻卡/盖章/飞卡动效进Debug菜单。依赖A。

## Requirements

- TBD

## Acceptance Criteria

- [ ] TBD

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
