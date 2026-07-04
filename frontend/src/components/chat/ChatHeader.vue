<script setup lang="ts">
// 顶部栏：标题 + 状态。
// - 场景模式：显示当前场景标题/难度/目标 + 节点进度「第 i/N 步」（M3.1）+ 「退出场景」。
// - 自由聊天：显示副标题 + 「选择场景」。
// - 「我的弱点」（M3）：两种模式都有，打开弱点面板（与场景选择面板同级互斥，由 App 编排）。
// - HSK 档位下拉（M3.1）：用户自报水平，改动即通过 updateHsk 事件上抛（useChat 持久化）。
import { computed } from 'vue'
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import type { Script } from '@/types'

const props = defineProps<{
  activeScript?: Script
  loading?: boolean
  beatIndex?: number | null // 场景 beat 指针（0 起）；null/undefined = 无场景
  hskLevel?: number | null // 用户自报 HSK 档位；null = 未设置
}>()
const emit = defineEmits<{
  openPicker: []
  exitScript: []
  openWeakness: []
  updateHsk: [level: number | null]
}>()

// 场景进度文案：推进中显示「第 i/N 步」；指针越过最后一个节点 = 收尾模式。
const progressText = computed(() => {
  if (!props.activeScript || props.beatIndex == null) return null
  const total = props.activeScript.beats.length
  return props.beatIndex >= total ? '收尾' : `第 ${props.beatIndex + 1}/${total} 步`
})

// 下拉改动 → 上抛 number | null（空串 = 「未设置」）。
function onHskChange(event: Event) {
  const value = (event.target as HTMLSelectElement).value
  emit('updateHsk', value === '' ? null : Number(value))
}
</script>

<template>
  <header class="flex items-start justify-between gap-2">
    <div>
      <h1 class="text-xl font-bold">小梅 · 中文学习伙伴</h1>
      <p v-if="activeScript" class="text-sm opacity-70">
        <BaseBadge variant="primary" class="mr-1">场景</BaseBadge>
        <BaseBadge v-if="progressText" variant="ghost" class="mr-1">{{ progressText }}</BaseBadge>
        {{ activeScript.title }}（{{ activeScript.level_range }}）· 目标：{{ activeScript.goal }}
      </p>
      <p v-else class="text-sm opacity-60">面向日本人的 AI 中文陪练 — M1 场景脚本</p>
    </div>
    <div class="flex shrink-0 items-center gap-1">
      <!-- HSK 自报档位：升降档的基准，存 localStorage，两种模式都能改 -->
      <select
        :value="hskLevel ?? ''"
        :disabled="loading"
        class="select select-bordered select-sm w-auto"
        title="自己的中文水平（升降档的基准）"
        @change="onHskChange"
      >
        <option value="">HSK 未设置</option>
        <option v-for="n in 6" :key="n" :value="n">HSK {{ n }}</option>
      </select>
      <BaseButton variant="ghost" size="sm" :disabled="loading" @click="$emit('openWeakness')">
        我的弱点
      </BaseButton>
      <BaseButton
        v-if="activeScript"
        variant="ghost"
        size="sm"
        :disabled="loading"
        @click="$emit('exitScript')"
      >
        退出场景
      </BaseButton>
      <BaseButton
        v-else
        variant="outline"
        size="sm"
        :disabled="loading"
        @click="$emit('openPicker')"
      >
        选择场景
      </BaseButton>
    </div>
  </header>
</template>
