<script setup lang="ts">
// 弱点面板（M3 FR11）：按 SRS 掌握度分组展示用户的错误点，让他"看见小梅记得什么"。
// 分组顺序：待复习 → 巩固中 → 已掌握；同组内按犯错次数降序（错得最多的最靠前）。
import { computed, ref } from 'vue'
import { reviewError } from '@/api/errorApi'
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import {
  ERROR_TYPE_TONE,
  MASTERY_ORDER,
  MASTERY_TONE,
} from '@/constants/errorTypes'
import { t } from '@/lib/i18n'
import type { MasteryState, StoredErrorOut } from '@/types'

const props = defineProps<{ rows: StoredErrorOut[]; loading?: boolean; error?: string | null }>()
// close：关面板；changed：手动「我会了」后请父组件重新拉一遍 /errors（数据源单一在父，同 VocabPanel）。
const emit = defineEmits<{ close: []; changed: [] }>()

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
  if (diffHours <= 0) return t('weakness.reviewDue')
  if (diffHours < 24) return t('weakness.reviewHours', { n: Math.max(1, Math.round(diffHours)) })
  return t('weakness.reviewDays', { n: Math.round(diffHours / 24) })
}

function masteryLabel(state: MasteryState): string {
  return t('mastery.' + state)
}

// ── 我会了（M4.7 R3 逃生阀）──────────────────────────────────────────
// 用户自评已掌握 → 后端推进该错误点 SRS（间隔拉长、掌握度进一档）→ 刷新列表看它换组/退休。
// 给"小梅问了、其实我会了、但没在对话里重新产出该点"这种（原本每 session 都被反复问）的确定性出口。
const reviewing = ref<number | null>(null)
const actionError = ref<string | null>(null)
async function onReviewed(id: number) {
  if (reviewing.value) return
  reviewing.value = id
  actionError.value = null
  try {
    await reviewError(id)
    emit('changed') // 让父组件重拉 /errors
  } catch (e) {
    actionError.value = e instanceof Error ? e.message : String(e)
  } finally {
    reviewing.value = null
  }
}
</script>

<template>
  <main class="paper-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center justify-between">
      <h2 class="font-hand text-lg font-semibold">{{ t('weakness.title') }}</h2>
      <BaseButton variant="ghost" size="xs" @click="$emit('close')">{{ t('common.close') }}</BaseButton>
    </div>

    <p v-if="loading" class="opacity-60">{{ t('common.loading') }}</p>
    <p v-else-if="error" class="text-warn">{{ t('common.loadFailed') }}：{{ error }}{{ t('common.backendHint') }}</p>

    <!-- 空状态：还没有任何错误记录 -->
    <p v-else-if="rows.length === 0" class="py-8 text-center text-sm opacity-60">
      {{ t('weakness.empty') }}
    </p>

    <!-- 操作错误（「我会了」失败）：小提示，不打断列表 -->
    <p v-if="actionError" class="mb-2 text-xs text-warn">{{ t('common.actionFailed') }}：{{ actionError }}</p>

    <!-- 按掌握度分组（行入场 stagger：全局连续行号，30ms/行——纸片鱼贯落下） -->
    <div v-for="group in grouped" :key="group.state" class="mb-4">
      <h3 class="mb-2 flex items-center gap-2 text-sm font-bold opacity-70">
        <BaseBadge :tone="MASTERY_TONE[group.state]">{{ masteryLabel(group.state) }}</BaseBadge>
        <span class="opacity-60">{{ t('common.countItems', { n: group.items.length }) }}</span>
      </h3>

      <div class="grid gap-2">
        <div
          v-for="(row, ri) in group.items"
          :key="`${row.type}|${row.correction}`"
          class="weakness-row stagger-in flex flex-wrap items-center gap-2 rounded-[var(--radius-card)] bg-[var(--paper)] p-3 text-sm shadow-[var(--shadow-soft)]"
          :style="{ '--stagger-i': ri }"
        >
          <BaseBadge :tone="ERROR_TYPE_TONE[row.type] ?? 'ghost'">
            {{ t('errorType.' + row.type) }}
          </BaseBadge>
          <span>
            <span class="text-warn/80 line-through">{{ row.original }}</span>
            <span class="mx-1">→</span>
            <span class="text-ok font-semibold">{{ row.correction }}</span>
          </span>
          <BaseBadge tone="ghost">{{ t('weakness.occurrence', { n: row.occurrence_count }) }}</BaseBadge>
          <!-- 我会了：仅对还没掌握的点显示；点一下 SRS 前进、下次不再天天冒（复用生词本的交互/样式） -->
          <button
            v-if="row.mastery_state !== 'mastered'"
            class="remembered-btn ml-auto cursor-pointer whitespace-nowrap rounded-full px-[0.6rem] py-[0.2rem] text-[0.78rem] text-[var(--matcha)]"
            :disabled="reviewing === row.id"
            :title="t('weakness.gotItHint')"
            @click="onReviewed(row.id)"
          >
            ✓ {{ t('weakness.gotIt') }}
          </button>
          <span
            class="text-xs opacity-60"
            :class="row.mastery_state === 'mastered' ? 'ml-auto' : ''"
          >
            {{ t('weakness.reviewLabel') }}：{{ relativeReview(row.next_review_at) }}
          </span>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
/* 弱点条目：手绘描边留 CSS（--border-sketch 整条 shorthand）；底色/圆角/软影已原子化到模板 class */
.weakness-row {
  border: var(--border-sketch);
}

/* 「我会了」按钮：抹茶描边的小纸片，点了推进 SRS（复用 VocabPanel 的 remembered-btn 手感）。
   派生色描边/底 + transition + 组合态留 CSS（结构/字色/字号/内距/圆角已原子化）。 */
.remembered-btn {
  border: 1.5px solid color-mix(in srgb, var(--matcha) 45%, transparent);
  background: color-mix(in srgb, var(--matcha) 8%, var(--paper));
  transition:
    background var(--dur-quick, 150ms) ease,
    transform 100ms ease;
}
.remembered-btn:hover:not(:disabled) {
  background: color-mix(in srgb, var(--matcha) 16%, var(--paper));
}
.remembered-btn:active:not(:disabled) {
  transform: scale(0.94);
}
.remembered-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.remembered-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
</style>
