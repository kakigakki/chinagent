<script setup lang="ts">
// 顶部栏（M4.4 瘦身版）：标题 + 操作按钮。
// 场景横幅和「第 i/N 步」进度徽章已迁去舞台（StageView 的信息层）——
// header 只剩 标题 / HSK 档位 / ⚙︎ 设置 / 我的弱点 / 选择场景（或退出场景）。
// - HSK 档位下拉（M3.1）：用户自报水平，改动即通过 updateHsk 事件上抛（useChat 持久化）。
// - ⚙︎ 设置（M3.5）：拼音标注 / 自动朗读开关（lib/prefs.ts 全局单例，直接 import 读写）；
//   M4.4 加「更换老师」条目（Q7 多角色插座——V1 只有小梅，置灰敬请期待）。
import { CHARACTERS } from '@/characters'
import BaseButton from '@/components/base/BaseButton.vue'
import { autoRead, pinyinOn, setAutoRead, setPinyinOn } from '@/lib/prefs'
import type { Script } from '@/types'

defineProps<{
  activeScript?: Script // 有值 = 场景模式（按钮切成「退出场景」；横幅本体在舞台上）
  loading?: boolean
  hskLevel?: number | null // 用户自报 HSK 档位；null = 未设置
}>()
const emit = defineEmits<{
  openPicker: []
  exitScript: []
  openWeakness: []
  updateHsk: [level: number | null]
}>()

// 下拉改动 → 上抛 number | null（空串 = 「未设置」）。
function onHskChange(event: Event) {
  const value = (event.target as HTMLSelectElement).value
  emit('updateHsk', value === '' ? null : Number(value))
}

// 设置面板的两个 toggle：改动直接走 prefs 的 setter（内部写回 localStorage）。
function onPinyinChange(event: Event) {
  setPinyinOn((event.target as HTMLInputElement).checked)
}
function onAutoReadChange(event: Event) {
  setAutoRead((event.target as HTMLInputElement).checked)
}
</script>

<template>
  <header class="flex items-center justify-between gap-2">
    <h1 class="font-hand text-xl font-bold">小梅 · 中文学习伙伴</h1>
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
      <!-- ⚙︎ 设置：拼音标注 / 自动朗读 / 更换老师。daisyUI dropdown：按钮聚焦时显示内容 -->
      <div class="dropdown dropdown-end">
        <div tabindex="0" role="button" class="btn btn-ghost btn-sm px-2" title="语音、拼音与老师设置">
          ⚙︎
        </div>
        <div tabindex="0" class="dropdown-content rounded-box bg-base-100 z-10 w-56 p-3 shadow-lg">
          <label class="label cursor-pointer py-1">
            <span class="label-text">拼音标注</span>
            <input
              type="checkbox"
              class="toggle toggle-sm toggle-primary"
              :checked="pinyinOn"
              @change="onPinyinChange"
            />
          </label>
          <label class="label cursor-pointer py-1">
            <span class="label-text">自动朗读</span>
            <input
              type="checkbox"
              class="toggle toggle-sm toggle-primary"
              :checked="autoRead"
              @change="onAutoReadChange"
            />
          </label>
          <!-- 更换老师（M4.4，Q7 插座）：V1 只有小梅——置灰列出，第二位老师到任前敬请期待 -->
          <div class="mt-2 border-t pt-2" :style="{ borderColor: 'rgba(63,58,51,.12)' }">
            <div class="mb-1 text-xs opacity-60">更换老师</div>
            <button
              v-for="c in CHARACTERS"
              :key="c.id"
              class="btn btn-ghost btn-xs w-full justify-start"
              disabled
              title="更多老师敬请期待"
            >
              {{ c.name }} · {{ c.tagline }}（敬请期待）
            </button>
          </div>
        </div>
      </div>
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
