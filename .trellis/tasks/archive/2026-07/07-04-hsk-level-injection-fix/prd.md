# HSK 档位注入力度不足の修正

## Goal

ユーザー実測：HSK1 と 6 で応答が変わらない。配管は通っている＝一行注入では few-shot の中級引力に負ける。等級帯別の具体的行動約束（語彙帯/句長/禁止項/日本語補助）に強化し、A/B 実測で前後対比。

## Requirements

诊断（实测确认）：管道通（前端发→后端拼→有测试），但注入只有一行「HSK n」——
模型模仿 tutor.py few-shot 的中级语感，数字被无视（HSK1 被满嘴 City Pop/OST 糊脸）。
修复：`prompts/level.py` 把档位翻译成分档**行为约束**（初级=基础词表+句长≤10字+禁外来语成语+
日语补助+正反示范；中级=日常词+顺口解释难词；高级=母语水平+禁止刻意简化），
并声明优先级高于示例语感。

## Acceptance Criteria

- [x] A/B 实测（同问「你喜欢听什么歌」）：改前 HSK1≈HSK6（都是 City Pop 级）；
      改后 HSK1=「我喜欢中文歌。你呢？」/ HSK6=慵懒长句聊深——档位肉眼可辨。
- [x] 测试更新（分档关键词断言替代逐字整行）；84 passed / ruff 绿。
- [x] 教训入库：给模型"数字"没用，要翻译成"行为"。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
