<script setup lang="ts">
// 脚本任务清单（闯关目标）：脚本模式下浮在消息区上方的一张小卡。
// 列出该脚本的用户可见小目标；对话中 AI 判官判定达成 → 对应项从空框翻成打勾（带动画）。
// 纯展示：数据来自 useChat 的 goals / goalsMet（单调点亮），本组件不请求、不改状态。
import { t } from '@/lib/i18n'

defineProps<{
  goals: string[]
  met: boolean[]
}>()
</script>

<template>
  <div class="goals-card font-hand rounded-[var(--radius-card)] px-3 py-2 text-sm">
    <div class="mb-1 text-[0.75rem] font-semibold text-[var(--ink-soft)]">{{ t('script.goalsTitle') }}</div>
    <ul class="flex flex-col gap-1">
      <li v-for="(g, i) in goals" :key="i" class="flex items-center gap-2 leading-snug">
        <!-- 勾选框：未达成空框、达成打勾（打勾时一个小小的弹入动画） -->
        <span
          class="goal-box inline-flex h-[1.15rem] w-[1.15rem] shrink-0 items-center justify-center rounded-[6px] text-[0.7rem]"
          :class="met[i] ? 'goal-box--done' : 'goal-box--todo'"
        >
          <span v-if="met[i]" class="goal-check">✓</span>
        </span>
        <span :class="met[i] ? 'text-[var(--ink-soft)] line-through' : 'text-[var(--ink)]'">
          {{ g }}
        </span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
/* 任务卡：抹茶淡底轻卡（同 assess-invite 语汇；派生色留 CSS，结构原子化到模板 class） */
.goals-card {
  background: color-mix(in srgb, var(--matcha) 6%, var(--paper));
  border: 1.5px solid color-mix(in srgb, var(--matcha) 30%, transparent);
  box-shadow: var(--shadow-soft);
}

/* 空框：细描边、纸底（派生色 + 组合态留 CSS） */
.goal-box--todo {
  border: 1.5px solid color-mix(in srgb, var(--ink) 25%, transparent);
  background: var(--paper-lite);
}
/* 达成：抹茶实底白勾 */
.goal-box--done {
  border: 1.5px solid transparent;
  background: var(--matcha);
  color: var(--paper-lite);
}
/* 打勾弹入（Q13 高频微反馈：过冲微弹） */
.goal-check {
  animation: check-pop var(--dur-quick, 150ms) var(--ease-pop, ease-out) both;
}
@keyframes check-pop {
  from {
    opacity: 0;
    transform: scale(0.3);
  }
}
@media (prefers-reduced-motion: reduce) {
  .goal-check {
    animation: none;
  }
}
</style>
