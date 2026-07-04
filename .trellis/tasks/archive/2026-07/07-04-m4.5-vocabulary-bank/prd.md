# M4.5 生词本：主动词汇（复用 M3 SRS 引擎）

## Goal

补上错误记忆的盲区——错误记忆是**反应式**的（只抓你用过且错的），抓不到"你根本不知道、
所以从没用过"的词。生词本让用户**主动收集/学习新词**，用**同一套 SRS**（`services/srs.py`）复习，
把记忆引擎从「改错」扩展到「学新」。学习目标：**复用已有引擎**扩新能力。规格见 `docs/prd-vocabulary-bank.md`。

## 范围（含本期的取舍）

- ✅ 本期做：VocabItem 表（SRS 字段对齐 StoredError，共用 srs.py）/ 手动加词 / 小梅按目标推荐
  （structured output）/ 生词本列表（词·拼音·日语释义·掌握度，可增删）/ 到期词回灌到**自由聊天**
  （让小梅自然用到，≤2 个，不进场景模式免得和 beat/纠错抢注入）。
- ⏸ 留给 M4.6：**对话中点词加入**（`source=clicked`）——依赖点词查义（已划 M4.6）。本期数据模型
  保留 `clicked` 枚举值不接线。
- ❌ 不做：成体系 HSK 分级词库课程 / 词卡商店 / 集中复习模式（M5）。**克制：别做成背单词 App**。

## Requirements

### R1. 数据模型 VocabItem（复用引擎的地基）
- 新表 `vocab_items`：`id / user_id(FK+index) / word / pinyin / meaning_ja / source(clicked|manual|suggested)
  / mastery_state / ease_factor / interval_days / next_review_at(index) / added_at`。
- SRS 五字段命名与 StoredError 完全一致 → 直接喂 `srs.initial_state()` / `srs.schedule()`。
- `(user_id, word)` 联合唯一约束（同一词不重复收，仿 error_store 的 dedup 教训）。

### R2. vocab_store 服务（照搬 error_store 的模式）
- `add_vocab(session, user_id, word, pinyin, meaning_ja, source)`：UPSERT（已存在则忽略/不报错），
  新词用 `srs.initial_state()` 定初始 SRS。
- `list_vocab` / `delete_vocab(id)` / `due_vocab(user_id, now, limit=2)` / `mark_reviewed(...)`（复用 `_apply_srs` 思路）。

### R3. 加词两来源（本期）
- 手动加词：`POST /vocab {word}` → 后端用 LLM 补 pinyin + meaning_ja（pypinyin 出拼音、
  一次小调用出日语释义；或合一次 structured output）→ 落库。
- 小梅推荐：`POST /vocab/suggest {count}` → structured output 产 N 个候选（结合用户 HSK 档位/近期话题），
  **只返回候选给前端确认**，不自动落库（用户勾选才加——避免硬塞）。

### R4. 到期词回灌（差异化：SRS 复现）
- 自由聊天时（无 script_id），chat 路由捞 `due_vocab`（≤2），拼一小节「生词复现」提示小梅
  自然地把这些词用进对话（同 review.py 的"薄弱点复现"手法，独立小节）。
- 判定"用对了"搭 `/detect` 便车（同 M3-d/M3.1 的 reviews 机制思路）：识别调用顺带判定
  清单里的生词有没有被用户正确用上 → `mark_reviewed`。**若判定接线复杂度过高，本期可先只做
  "回灌+展示"，SRS 前进留到能搭上 detect 时再接**（在 design 里定夺，别硬塞坏 detect 的黄金集）。

### R5. 生词本 UI
- 新面板 `VocabPanel.vue`：与 ScriptPicker/WeaknessPanel 同级互斥（顶部栏入口「生词本」）。
  列表按 SRS 状态分组（待复习→巩固中→已掌握），每行：词 + 拼音（ruby 复用 PinyinText）+ 日语释义
  + 掌握度徽章 + 🔊 + 删除。空状态。
- 手动加词输入框 + 「让小梅推荐」按钮（弹出候选，勾选加入）。
- 视觉走 M4.4 tokens（便签/纸感），与弱点面板区分：弱点="错的"，生词="要学的"。

## Constraints

- 后端教材级注释；SRS 逻辑**只用 srs.py 现成纯函数**，不重写调度；不引入新依赖。
- detect 的黄金集/evals 不能因生词判定退步——若给 detect prompt 加生词判定，必须跑 `run_detect.py` 确认无回归。
- 前端复用 M4.4 的 tokens/PinyinText/useAudio/BaseBadge 等，不再造轮子。
- 与 M4.4 一样：LLM 文本路径动了就要意识到 evals 影响。

## Acceptance Criteria

- [x] 手动加「熊猫」→ xióng māo/パンダ/待复习，列表出现（research/vocab-loop.md）。
- [x] 推荐（HSK3）产出 地铁/超市/附近，各带拼音+日语义+理由；勾选才入库。
- [x] 到期「熊猫」被小梅自然带出且保持可爱人设（research/vocab-loop.md）。
- [x] 删词有；SRS 真复用 srs.apply_to_row（单测 add→due→mark_reviewed 精确断言 schedule）。
- [x] pytest 113 / ruff / build 全绿；未碰 detect prompt（evals 免跑）。UI 真机目检并入 M4.4 签收批次。
