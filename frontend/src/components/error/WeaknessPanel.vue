<script setup lang="ts">
// 弱点面板（M3 FR11）：按 SRS 掌握度分组展示用户的错误点，让他"看见小梅记得什么"。
// 分组顺序：待复习 → 巩固中 → 已掌握；同组内按犯错次数降序（错得最多的最靠前）。
import { computed } from 'vue'
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import {
  ERROR_TYPE_LABELS,
  ERROR_TYPE_TONE,
  MASTERY_LABELS,
  MASTERY_ORDER,
  MASTERY_TONE,
} from '@/constants/errorTypes'
import type { MasteryState, StoredErrorOut } from '@/types'

const props = defineProps<{ rows: StoredErrorOut[]; loading?: boolean; error?: string | null }>()
defineEmits<{ close: [] }>()

// 按掌握度分组 + 组内按 occurrence_count 降序。返回 [组名, 行[]] 的数组，空组不出现。
const grouped = computed(() => {
  return MASTERY_ORDER.map((state) => {
    const items = props.rows
      .filter((r) => r.mastery_state === state)
      .sort((a, b) => b.occurrence_count - a.occurrence_count)
    return { state, items }
  }).filter((g) => g.items.length > 0)
})

// 下次复习时间的相对表述（极简三档：已到期 / N 小时后 / N 天后），不引日期库。
// 后端存的是 naive UTC（无时区后缀的 ISO 字符串），补一个 Z 再解析才不会被当成本地时间。
function relativeReview(iso: string): string {
  const normalized = iso.endsWith('Z') || iso.includes('+') ? iso : `${iso}Z`
  const diffHours = (new Date(normalized).getTime() - Date.now()) / 3_600_000
  if (diffHours <= 0) return '已到期'
  if (diffHours < 24) return `${Math.max(1, Math.round(diffHours))} 小时后`
  return `${Math.round(diffHours / 24)} 天后`
}

function masteryLabel(state: MasteryState): string {
  return MASTERY_LABELS[state]
}
</script>

<template>
  <main class="paper-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center justify-between">
      <h2 class="font-hand text-lg font-semibold">我的弱点 · 小梅记得的错</h2>
      <BaseButton variant="ghost" size="xs" @click="$emit('close')">关闭</BaseButton>
    </div>

    <p v-if="loading" class="opacity-60">加载中…</p>
    <p v-else-if="error" class="text-warn">加载失败：{{ error }}（后端起了吗？）</p>

    <!-- 空状态：还没有任何错误记录 -->
    <p v-else-if="rows.length === 0" class="py-8 text-center text-sm opacity-60">
      还没有记录——跟小梅多聊几句，她会悄悄记下你的薄弱点，并在之后的对话里帮你巩固。
    </p>

    <!-- 按掌握度分组（行入场 stagger：全局连续行号，30ms/行——纸片鱼贯落下） -->
    <div v-for="group in grouped" :key="group.state" class="mb-4">
      <h3 class="mb-2 flex items-center gap-2 text-sm font-bold opacity-70">
        <BaseBadge :tone="MASTERY_TONE[group.state]">{{ masteryLabel(group.state) }}</BaseBadge>
        <span class="opacity-60">{{ group.items.length }} 个</span>
      </h3>

      <div class="grid gap-2">
        <div
          v-for="(row, ri) in group.items"
          :key="`${row.type}|${row.correction}`"
          class="weakness-row stagger-in flex flex-wrap items-center gap-2 p-3 text-sm"
          :style="{ '--stagger-i': ri }"
        >
          <BaseBadge :tone="ERROR_TYPE_TONE[row.type] ?? 'ghost'">
            {{ ERROR_TYPE_LABELS[row.type] ?? row.type }}
          </BaseBadge>
          <span>
            <span class="text-warn/80 line-through">{{ row.original }}</span>
            <span class="mx-1">→</span>
            <span class="text-ok font-semibold">{{ row.correction }}</span>
          </span>
          <BaseBadge tone="ghost">×{{ row.occurrence_count }} 次</BaseBadge>
          <span class="ml-auto text-xs opacity-60">复习：{{ relativeReview(row.next_review_at) }}</span>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
/* 弱点条目：纸白小卡（M4.4 Step 3——只换壳：底色/描边/圆角/软影全走 tokens，结构不动） */
.weakness-row {
  background: var(--paper);
  border: var(--border-sketch);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-soft);
}
</style>
