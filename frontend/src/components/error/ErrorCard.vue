<script setup lang="ts">
// 单张纠错卡：类型徽章 + ❌原话→✅正确说法 + 日语解释。
// M3.5：正确说法可以「听」（🔊 朗读——纠声调必须听得到正确音）和「看读音」
// （拼音开关开启时用 PinyinText 注音，点字还能单字发音）。
// M4.4 Step 3：视觉改成「老师的便签」——蜂蜜黄便签纸 + 顶部胶带贴角 + 交替小角度歪斜。
// 颜色只用 tokens（--honey / --border-sketch / --radius-card 经 color-mix 调浅，零新色值）。
import { computed } from 'vue'
import PinyinText from '@/components/PinyinText.vue'
import { useAudio } from '@/composables/useAudio'
import { ERROR_TYPE_BADGE, ERROR_TYPE_LABELS } from '@/constants/errorTypes'
import { pinyinOn } from '@/lib/prefs'
import type { ErrorRecord } from '@/types'

const props = defineProps<{ error: ErrorRecord }>()

const label = computed(() => ERROR_TYPE_LABELS[props.error.type] ?? props.error.type)
const badgeClass = computed(() => ERROR_TYPE_BADGE[props.error.type] ?? 'badge-neutral')

const { speaking, speak, stop } = useAudio()
const isSpeaking = computed(() => speaking.value === props.error.correction.trim())

function toggleSpeak() {
  if (isSpeaking.value) stop()
  else speak(props.error.correction)
}
</script>

<template>
  <div class="note relative p-3 text-sm">
    <div class="mb-1 flex items-center gap-2">
      <span class="badge badge-sm" :class="badgeClass">{{ label }}</span>
    </div>
    <div>
      <span class="text-error/80 line-through">{{ error.original }}</span>
      <span class="mx-1">→</span>
      <span class="text-success font-semibold">
        <PinyinText v-if="pinyinOn" :text="error.correction" />
        <template v-else>{{ error.correction }}</template>
      </span>
      <!-- 朗读"正确说法"：纠错的核心配套——听不到正确音，纠声调等于白纠 -->
      <button
        class="btn btn-ghost btn-xs ml-1 px-1 align-middle opacity-60 hover:opacity-100"
        :title="isSpeaking ? '停止朗读' : '朗读正确说法'"
        @click="toggleSpeak"
      >
        {{ isSpeaking ? '⏹' : '🔊' }}
      </button>
    </div>
    <p class="mt-1 text-xs opacity-80">{{ error.explanation }}</p>
  </div>
</template>

<style scoped>
/* 便签纸本体：蜂蜜黄浅调（--honey 掺纸色）+ 手绘描边 + 轻微歪斜。
   nth-child 交替倾斜方向（同一列表里第 1 张是标题 <p>，卡片从第 2 个子元素起——
   奇偶交替照样成立，不必较真从谁数起）。 */
.note {
  background: color-mix(in srgb, var(--honey) 16%, var(--paper));
  border: var(--border-sketch);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-soft);
  transform: rotate(-0.6deg);
}
.note:nth-child(even) {
  transform: rotate(0.7deg);
}

/* 胶带贴角：顶部中央一小条半透明蜂蜜色斜贴矩形（tokens 经 color-mix，零新色值） */
.note::before {
  content: '';
  position: absolute;
  top: -6px;
  left: 50%;
  width: 52px;
  height: 14px;
  margin-left: -26px;
  background: color-mix(in srgb, var(--honey) 55%, transparent);
  border: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
  border-radius: 2px;
  transform: rotate(-3deg);
}
</style>
