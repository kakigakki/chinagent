<script setup lang="ts">
// 已通关结算卡：通关点「继续」后留在场景，这张卡出现在聊天区底部（滚动区内）。
// 🎉「通关！」+ 达成的目标（全打勾）+「回到主界面」按钮。输入框此时已禁用，
// 这张卡在视觉上接替了输入位置，给用户明确的下一步选择：留下复习 or 回主界面。
import BaseButton from '@/components/base/BaseButton.vue'
import { t } from '@/lib/i18n'

defineProps<{
  title: string
  goals: string[]
}>()

const emit = defineEmits<{ back: [] }>()
</script>

<template>
  <div class="cleared-card font-hand my-3 rounded-[var(--radius-card)] p-4 text-center">
    <div class="text-lg font-bold">{{ t('celebration.clearedShort') }}</div>
    <p class="mt-0.5 text-sm text-[var(--ink-soft)]">{{ t('celebration.allDone', { title }) }}</p>

    <ul class="mx-auto mt-3 flex max-w-[280px] flex-col gap-1.5 text-left">
      <li v-for="(g, i) in goals" :key="i" class="flex items-center gap-2 text-sm">
        <span class="inline-flex h-[1.15rem] w-[1.15rem] shrink-0 items-center justify-center rounded-[6px] bg-[var(--matcha)] text-[0.7rem] text-[var(--paper-lite)]">
          ✓
        </span>
        <span class="text-[var(--ink-soft)]">{{ g }}</span>
      </li>
    </ul>

    <p class="mt-3 text-xs text-[var(--ink-soft)]">{{ t('celebration.reviewHint') }}</p>
    <BaseButton variant="primary" size="sm" class="mt-2" @click="emit('back')">{{ t('celebration.backToMain') }}</BaseButton>
  </div>
</template>

<style scoped>
/* 结算卡：蜂蜜暖底的庆祝卡（区别于普通气泡/纸卡），手绘描边 + 软影。派生色留 CSS。 */
.cleared-card {
  background: color-mix(in srgb, var(--honey) 14%, var(--paper));
  border: var(--border-sketch);
  color: var(--ink);
  box-shadow: var(--shadow-soft);
}
</style>
