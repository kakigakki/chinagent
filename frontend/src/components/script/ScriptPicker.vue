<script setup lang="ts">
// 场景选择面板：按 HSK 等级（1→6）分组展示脚本卡片，含 loading / error / 取消。
// 选中某卡片时把脚本 id 透传给父组件（select 事件）。
// M5：分组维度从「category」改成「hsk_level」——难度阶梯更直观；category 只留在卡片上做类型徽章。
import { computed } from 'vue'
import ScriptCard from './ScriptCard.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import type { Script } from '@/types'

const props = defineProps<{ scripts: Script[]; loading?: boolean; error?: string | null }>()
defineEmits<{ select: [id: string]; cancel: [] }>()

// 把脚本按 HSK 等级分组，返回按等级升序（1→6）排列的 [等级, 脚本[]] 数组。
const grouped = computed(() => {
  const byLevel = new Map<number, Script[]>()
  for (const s of props.scripts) {
    if (!byLevel.has(s.hsk_level)) byLevel.set(s.hsk_level, [])
    byLevel.get(s.hsk_level)!.push(s)
  }
  // Map → 数组并按等级升序排（模板 v-for 保证组的展示顺序）。
  return [...byLevel.entries()].sort((a, b) => a[0] - b[0])
})
</script>

<template>
  <main class="paper-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center justify-between">
      <h2 class="font-hand text-lg font-semibold">选择一个练习场景</h2>
      <BaseButton variant="ghost" size="xs" @click="$emit('cancel')">取消</BaseButton>
    </div>

    <p v-if="loading" class="opacity-60">加载中…</p>
    <p v-else-if="error" class="text-warn">加载脚本失败：{{ error }}（后端起了吗？）</p>

    <div v-for="[level, items] in grouped" :key="level" class="mb-4">
      <h3 class="mb-2 text-sm font-bold opacity-70">HSK {{ level }}</h3>
      <div class="grid gap-2">
        <ScriptCard v-for="s in items" :key="s.id" :script="s" @select="$emit('select', $event)" />
      </div>
    </div>
  </main>
</template>
