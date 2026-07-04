<script setup lang="ts">
// 单个场景卡片：分类大图标 + 标题 + 难度徽章 + 目标 + 角色。点击触发 select(脚本 id)。
// M4.4 Step 3：左侧加大号分类 emoji（绘本感），标题走手写体；结构与事件不变。
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseCard from '@/components/base/BaseCard.vue'
import { CATEGORY_EMOJI } from '@/constants/categories'
import type { Script } from '@/types'

defineProps<{ script: Script }>()
defineEmits<{ select: [id: string] }>()
</script>

<template>
  <BaseCard clickable class="text-left" @click="$emit('select', script.id)">
    <div class="flex items-start gap-3">
      <!-- 分类图标：场景插画到货前的绘本感担当 -->
      <span class="mt-0.5 text-3xl" aria-hidden="true">{{ CATEGORY_EMOJI[script.category] }}</span>
      <div class="min-w-0 flex-1">
        <div class="flex items-center justify-between gap-2">
          <span class="font-hand text-base font-semibold">{{ script.title }}</span>
          <BaseBadge>{{ script.level_range }}</BaseBadge>
        </div>
        <p class="mt-1 text-sm opacity-70">{{ script.goal }}</p>
        <p class="mt-1 text-xs opacity-50">{{ script.roles }}</p>
      </div>
    </div>
  </BaseCard>
</template>
