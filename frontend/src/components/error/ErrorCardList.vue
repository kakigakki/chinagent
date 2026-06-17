<script setup lang="ts">
// 一组纠错卡：跟在对应的对话回合后面展示，带一个「👩‍🏫 小梅的点评」小标题。
import ErrorCard from './ErrorCard.vue'
import type { ErrorRecord } from '@/types'

defineProps<{ errors: ErrorRecord[] }>()
</script>

<template>
  <div class="my-2 space-y-1.5">
    <p class="text-xs font-semibold opacity-60">👩‍🏫 小梅的点评（{{ errors.length }}）</p>
    <ErrorCard v-for="(e, k) in errors" :key="k" :error="e" />
  </div>
</template>
