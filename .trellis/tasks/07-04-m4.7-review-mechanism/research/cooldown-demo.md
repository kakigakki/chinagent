# M4.7 一期 冷却/防轰炸 实测（DB 层）
1) 新犯的错 next_review_at 比犯错时刻晚 4h（初始延迟，不立即到期）
2) 过了初始延迟 → 到期可浮现：['你是哪个国家']
3) 小梅考了它一次（record_surfaced 记 last_surfaced_at）
4) 5h 后新 session（< 20h 冷却）：
   chat 注入(respect_cooldown=True) → []  ← 冷却挡住，不再问
   detect 判定(respect_cooldown=False) → ['你是哪个国家']  ← 仍能判你这轮用对没
