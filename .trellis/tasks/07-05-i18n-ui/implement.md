# 执行计划：i18n 基建 + UI 本地化

## 阶段 1：核心 + 最小闭环

1. `src/lib/i18n.ts`：`locale` ref（默认 ja，读 localStorage）+ `setLocale()`（存储 + 设 `<html lang>`）
   + `t(key, params?)`（点路径查表 + `{param}` 插值 + 缺失返回 key）。
2. `src/i18n/ja.ts` + `src/i18n/zh.ts`：同构 message 表骨架（先放 common/settings 两区跑通）。
3. `main.ts`：启动时 `document.documentElement.lang = locale.value`。
4. `SettingsRows.vue`：加「言語 / 语言」切换行（JA/中文），接 `locale` + `setLocale`；
   顺手把该组件自身的开关标签（拼音/自动朗读/音效/测评/更换老师）抽成 key（验证闭环）。
   → 此时切语言，设置项文案即时变 = 闭环通。

## 阶段 2：逐区域抽字符串（按命名规范）

5. chat 区：ChatHeader、ChatInput(placeholder)、MessageBubble(訳 title/空占位)、MessageList(empty)、AssessDialog。
6. script 区：ScriptPicker、ScriptCard、ScriptGoals、ScriptCelebration、ScriptClearedCard。
7. error/vocab 区：ErrorCard、ErrorCardList、WeaknessPanel、VocabPanel。
8. stage：StageView 文案 + 角色 tagline（characters/index.ts 的 tagline 渲染处走 `t`）。
9. App.vue：onboarding 邀请、空状态、错误横幅文案。
10. 标签常量：errorTypes.ts 的 `ERROR_TYPE_LABELS` → `t('errorType.*')`；categories.ts 分类名（若渲染）→ `t('category.*')`。
11. 面向用户的错误串：useChat（「后端起了吗」等）→ `t('msg.*')`；核对 useAssess/api 层用户可见文案。

## 阶段 3：填全 message 表

12. 把阶段 2 收集的所有 key 在 ja.ts / zh.ts 补全：zh = 现成中文；ja = 自然日语翻译。

## 验证

13. `npm run build` 过。
14. 手测：默认日语；⚙ 切中文 → 全 UI 中文；切回日语；刷新保持。小梅对话/拼音/错题日语解释未被动。
15. `rg '[\x{4e00}-\x{9fff}]' src/components --glob '*.vue'` 抽查：模板渲染文本无遗留中文
    （注释、Debug 菜单、小梅台词类除外）。

## 回滚点

- 阶段 1 通过（闭环）再铺阶段 2；每区域可独立提交。抽取是等价替换，出错回滚对应组件。
