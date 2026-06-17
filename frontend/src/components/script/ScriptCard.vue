<script setup lang="ts">
// 单个场景卡片：标题 + 难度徽章 + 目标 + 角色。点击触发 select(脚本 id)。
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseCard from '@/components/base/BaseCard.vue'
import type { Script } from '@/types'

defineProps<{ script: Script }>()
defineEmits<{ select: [id: string] }>()
</script>

<template>
  <BaseCard clickable class="text-left" @click="$emit('select', script.id)">
    <div class="flex items-center justify-between">
      <span class="font-semibold">{{ script.title }}</span>
      <BaseBadge>{{ script.level_range }}</BaseBadge>
    </div>
    <p class="mt-1 text-sm opacity-70">{{ script.goal }}</p>
    <p class="mt-1 text-xs opacity-50">{{ script.roles }}</p>
  </BaseCard>
</template>
