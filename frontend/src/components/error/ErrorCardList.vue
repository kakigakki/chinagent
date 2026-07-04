<script setup lang="ts">
// 一组纠错卡：跟在对应的对话回合后面展示，带一个「👩‍🏫 小梅的点评」小标题。
// M4.4 Step 3：标题换手写体（老师手写的批注感）；间距略放宽给便签的胶带贴角留位置。
import ErrorCard from './ErrorCard.vue'
import type { ErrorRecord } from '@/types'

defineProps<{ errors: ErrorRecord[] }>()
</script>

<template>
  <div class="my-3 space-y-3">
    <p class="font-hand text-sm font-semibold opacity-70">👩‍🏫 小梅的点评（{{ errors.length }}）</p>
    <ErrorCard v-for="(e, k) in errors" :key="k" :error="e" />
  </div>
</template>
