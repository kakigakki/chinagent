# HSK 合規 eval に中級档（3/4）を追加

## Goal

run_level.py に HSK3/4 の中級档チェックを追加（総長下限上限/句長上限/本文片仮名禁止）。併せて括弧内（日本語補助区）を剥がしてから検査する方式に統一——初級 prompt は括弧日本語を奨励しており、現行の全文片仮名禁止と衝突する潜在誤報を解消。

## Requirements

- run_level.py 增加 HSK3/4 中级档（总长 25~160、小句均长 ≤15、假名禁令）。
- **产品决策（用户，07-04）：对话只有中文，一个日语词都不掺**——翻译功能（难词翻译等）将来另做。
  由此：①三处 prompt 清除日语辅助指令（tutor.py 降档/总原则/few-shot、level.py 初级档、
  scripts.py 通用降档）②eval 反向强化：任何假名=全档位违规（撤销原"剥括号豁免"方向）
  ③M3.1 legacy 黄金串同步（有意内容变更）。

## Acceptance Criteria

- [x] 4 档全量 24/24 = 100%（HSK1/3/4/6 × 6 问）。
- [x] 过程中校准评估器口径：中级档句号切句会冤枉逗号串联的自然中文 → 改小句均长（教训：
      eval 的 FAIL 先看是模型错还是尺子错）。
- [x] 假名禁令全档位生效（平+片、括号内也算）；prompt 三处日语指令清除；96→95 tests 全绿。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
