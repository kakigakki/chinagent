<script setup lang="ts">
// 单张纠错卡：类型徽章 + ❌原话→✅正确说法 + 日语解释。
import { computed } from 'vue'
import { ERROR_TYPE_BADGE, ERROR_TYPE_LABELS } from '@/constants/errorTypes'
import type { ErrorRecord } from '@/types'

const props = defineProps<{ error: ErrorRecord }>()

const label = computed(() => ERROR_TYPE_LABELS[props.error.type] ?? props.error.type)
const badgeClass = computed(() => ERROR_TYPE_BADGE[props.error.type] ?? 'badge-neutral')
</script>

<template>
  <div class="rounded-box border-warning/40 bg-warning/10 border p-3 text-sm">
    <div class="mb-1 flex items-center gap-2">
      <span class="badge badge-sm" :class="badgeClass">{{ label }}</span>
    </div>
    <div>
      <span class="text-error/80 line-through">{{ error.original }}</span>
      <span class="mx-1">→</span>
      <span class="text-success font-semibold">{{ error.correction }}</span>
    </div>
    <p class="mt-1 text-xs opacity-80">{{ error.explanation }}</p>
  </div>
</template>
