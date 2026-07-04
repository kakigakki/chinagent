<script setup lang="ts">
// 单个场景卡片：分类大图标 + 标题 + 难度徽章 + 目标 + 角色。点击触发 select(脚本 id)。
// M4.4 Step 3：左侧加大号分类 emoji（绘本感），标题走手写体；结构与事件不变。
import { computed } from 'vue'
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseCard from '@/components/base/BaseCard.vue'
import { CATEGORY_EMOJI } from '@/constants/categories'
import { t } from '@/lib/i18n'
import { dispGoal, dispRoles, dispTitle } from '@/lib/scriptDisplay'
import type { Script } from '@/types'

// timesCompleted：该脚本通关过几次（0 / undefined = 没通关过）。>0 显示「已通关 ✓」徽章。
const props = defineProps<{ script: Script; timesCompleted?: number }>()
defineEmits<{ select: [id: string]; delete: [id: string] }>()

// 是否通关过（徽章显隐）。
const cleared = computed(() => (props.timesCompleted ?? 0) > 0)

// 只有自定义脚本才给删除按钮（内置脚本删不掉，后端也会 404）。
const isCustom = computed(
  () => props.script.category === 'custom' || props.script.id.startsWith('custom-'),
)
</script>

<template>
  <BaseCard clickable class="text-left" @click="$emit('select', script.id)">
    <div class="flex items-start gap-3">
      <!-- 分类图标：场景插画到货前的绘本感担当 -->
      <span class="mt-0.5 text-3xl" aria-hidden="true">{{ CATEGORY_EMOJI[script.category] }}</span>
      <div class="min-w-0 flex-1">
        <div class="flex items-center justify-between gap-2">
          <span class="font-hand text-base font-semibold">
            {{ dispTitle(script) }}
            <!-- 通关过：标题后跟一个「已通关 ✓」小徽章（重玩不禁用） -->
            <span
              v-if="cleared"
              class="cleared-badge ml-1 inline-block rounded-full px-1.5 py-0.5 align-middle text-[0.62rem] font-normal"
            >
              ✓ {{ t('script.cleared') }}
            </span>
          </span>
          <div class="flex shrink-0 items-center gap-1">
            <BaseBadge>{{ script.level_range }}</BaseBadge>
            <!-- 删除仅对自定义脚本：@click.stop 避免连带触发卡片的 select -->
            <button
              v-if="isCustom"
              type="button"
              class="del-btn inline-flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-full border-0 bg-transparent text-sm"
              :title="t('script.deleteCustom')"
              :aria-label="t('script.deleteCustom')"
              @click.stop="$emit('delete', script.id)"
            >
              🗑
            </button>
          </div>
        </div>
        <p class="mt-1 text-sm opacity-70">{{ dispGoal(script) }}</p>
        <p class="mt-1 text-xs opacity-50">{{ dispRoles(script) }}</p>
      </div>
    </div>
  </BaseCard>
</template>

<style scoped>
/* 删除小按钮：静默透明，hover 时透出一层淡砖红提示"删除"（tokens 派生，零裸色值） */
.del-btn {
  color: color-mix(in srgb, var(--ink) 45%, transparent);
  transition:
    background var(--dur-quick, 150ms) ease,
    color var(--dur-quick, 150ms) ease;
}
.del-btn:hover {
  background: color-mix(in srgb, var(--brick) 14%, transparent);
  color: var(--brick);
}

/* 「已通关」徽章：抹茶淡底绿字（派生色留 CSS，结构/字号原子化到模板 class） */
.cleared-badge {
  background: color-mix(in srgb, var(--matcha) 14%, transparent);
  color: var(--matcha);
}
</style>
