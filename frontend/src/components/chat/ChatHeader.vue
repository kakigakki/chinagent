<script setup lang="ts">
// 顶部栏：标题 + 状态。
// - 场景模式：显示当前场景标题/难度/目标 + 「退出场景」。
// - 自由聊天：显示副标题 + 「选择场景」。
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import type { Script } from '@/types'

defineProps<{ activeScript?: Script; loading?: boolean }>()
defineEmits<{ openPicker: []; exitScript: [] }>()
</script>

<template>
  <header class="flex items-start justify-between gap-2">
    <div>
      <h1 class="text-xl font-bold">小梅 · 中文学习伙伴</h1>
      <p v-if="activeScript" class="text-sm opacity-70">
        <BaseBadge variant="primary" class="mr-1">场景</BaseBadge>
        {{ activeScript.title }}（{{ activeScript.level_range }}）· 目标：{{ activeScript.goal }}
      </p>
      <p v-else class="text-sm opacity-60">面向日本人的 AI 中文陪练 — M1 场景脚本</p>
    </div>
    <BaseButton
      v-if="activeScript"
      variant="ghost"
      size="sm"
      :disabled="loading"
      @click="$emit('exitScript')"
    >
      退出场景
    </BaseButton>
    <BaseButton v-else variant="outline" size="sm" :disabled="loading" @click="$emit('openPicker')">
      选择场景
    </BaseButton>
  </header>
</template>
