# M5 执行计划（分阶段）
## Part A 脚本库重构（本期，dispatch）
- [ ] Script +hsk_level（后端+前端 types）；level_range="HSK n"。
- [ ] scripts.py 重写成 12 个脚本（每级 2，d1 保留），填全字段。
- [ ] ScriptCategory +social/interest；categories.ts 补 label/emoji。
- [ ] ScriptPicker 改按 hsk_level 分组。
- [ ] 测试：_D1_LEGACY_GOLDEN 改结构断言；d1 保 4 beats；pytest+ruff+build 绿。
## Part B 自定义脚本（后续）
## Part C 水平测评（后续）
