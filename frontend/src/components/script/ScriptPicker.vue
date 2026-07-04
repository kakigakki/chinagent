<script setup lang="ts">
// 场景选择面板：按分类分组展示脚本卡片，含 loading / error / 取消。
// 选中某卡片时把脚本 id 透传给父组件（select 事件）。
import { computed } from 'vue'
import ScriptCard from './ScriptCard.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import { CATEGORY_LABELS } from '@/constants/categories'
import type { Script, ScriptCategory } from '@/types'

const props = defineProps<{ scripts: Script[]; loading?: boolean; error?: string | null }>()
defineEmits<{ select: [id: string]; cancel: [] }>()

// 把脚本按分类分组，面板里分块展示。
const grouped = computed(() => {
  const groups: Partial<Record<ScriptCategory, Script[]>> = {}
  for (const s of props.scripts) {
    ;(groups[s.category] ??= []).push(s)
  }
  return groups
})
</script>

<template>
  <main class="paper-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center justify-between">
      <h2 class="font-hand text-lg font-semibold">选择一个练习场景</h2>
      <BaseButton variant="ghost" size="xs" @click="$emit('cancel')">取消</BaseButton>
    </div>

    <p v-if="loading" class="opacity-60">加载中…</p>
    <p v-else-if="error" class="text-error">加载脚本失败：{{ error }}（后端起了吗？）</p>

    <div v-for="(items, cat) in grouped" :key="cat" class="mb-4">
      <h3 class="mb-2 text-sm font-bold opacity-70">
        {{ CATEGORY_LABELS[cat as ScriptCategory] ?? cat }}
      </h3>
      <div class="grid gap-2">
        <ScriptCard v-for="s in items" :key="s.id" :script="s" @select="$emit('select', $event)" />
      </div>
    </div>
  </main>
</template>
