<script setup lang="ts">
// 共享卡牌组件（测评 + 复习复用）：物理卡叠 + 顶卡翻卡入场 + 小梅题 TTS。
// 只管"卡片这层壳"——卡面内容由各视图经默认插槽填（题面 / 判分 / 盖章）。
// - stackDepth：身后垫几张卡沿（拟物牌叠，0~5；测评传 0 = 单张、复习传 min(剩余,6)-1）。
// - question：小梅的题（TTS 读的就是它）。
// - cardKey：变化即触发顶卡翻卡入场动画（Vue 按 key 重建元素，动画重播）。
import { computed, onUnmounted, watch } from 'vue'
import { useAudio } from '@/composables/useAudio'
import { autoRead } from '@/lib/prefs'
import { t } from '@/lib/i18n'

const props = withDefaults(
  defineProps<{
    question: string
    stackDepth?: number
    cardKey?: string | number
  }>(),
  { stackDepth: 0, cardKey: 0 },
)

const { speak, speaking, stop } = useAudio()

// 身后卡沿数：封顶 5（+ 顶卡 = 最多 6，见 PRD 堆叠规则）。
const backs = computed(() => Math.max(0, Math.min(props.stackDepth, 5)))
const isSpeaking = computed(() => speaking.value === props.question.trim())

// 身后每张卡沿的拟物错位：越靠下，越往下偏 + 交替微旋 + 更淡（分层阴影靠 CSS）。
function backStyle(i: number) {
  const dir = i % 2 === 0 ? 1 : -1
  return {
    transform: `translateY(${i * 5}px) rotate(${dir * i * 0.9}deg)`,
    opacity: `${Math.max(0.25, 0.7 - i * 0.12)}`,
    zIndex: `${-i}`,
  }
}

function toggleSpeak() {
  if (isSpeaking.value) stop()
  else speak(props.question)
}

// 换卡（含**首题**）：停掉上一条 TTS；若「自动朗读」开着，读题。
// immediate:true 是关键——watch 默认只在 cardKey **变化**时触发，首张卡(初始)不算变化、
// 会漏掉自动朗读（实测"第一题不读、第二题才读"就是这个）；immediate 让首张也读。
watch(
  () => props.cardKey,
  () => {
    stop()
    if (autoRead.value && props.question) speak(props.question)
  },
  { immediate: true },
)
onUnmounted(stop)
</script>

<template>
  <div class="cs-wrap relative">
    <!-- 身后卡沿（拟物牌叠）：绝对定位在顶卡框内，各自错位。 -->
    <div v-for="i in backs" :key="i" class="cs-back absolute inset-0 rounded-[var(--radius-bubble)]" :style="backStyle(i)" aria-hidden="true"></div>

    <!-- 顶卡：cardKey 变 → 旧卡飞走、新卡翻入（Transition out-in）；内容走插槽；右下 🔊 读题。 -->
    <Transition name="cs" mode="out-in">
      <div :key="cardKey" class="cs-top relative rounded-[var(--radius-bubble)] px-4 py-4 leading-[1.7]">
        <slot />
        <button
          class="cs-speak absolute bottom-2 right-2 cursor-pointer border-0 bg-transparent text-[0.95rem]"
          :class="{ 'cs-speak--on': isSpeaking }"
          :title="isSpeaking ? t('common.stopRead') : t('chat.speak')"
          @click="toggleSpeak"
        >
          {{ isSpeaking ? '⏹' : '🔊' }}
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.cs-wrap {
  min-height: 6.5rem;
}
/* 顶卡：便签淡底 + 手绘描边 + 软影（厚度感）。 */
.cs-top {
  background: var(--paper-lite);
  border: var(--border-sketch);
  box-shadow: var(--shadow-soft);
  transform-origin: 50% 0;
}
/* 换卡：旧卡飞走（上移+旋+淡出），新卡翻入（rotateX）。out-in 保证先走后来。 */
.cs-enter-active {
  animation: cs-flip 300ms var(--ease-paper, ease-out) both;
}
.cs-leave-active {
  transition:
    opacity 200ms ease,
    transform 200ms ease;
}
.cs-leave-to {
  opacity: 0;
  transform: translateY(-26px) rotate(-5deg);
}
/* 身后卡沿：同底色 + 描边，分层阴影靠自身软影叠出厚度。 */
.cs-back {
  background: var(--paper-lite);
  border: var(--border-sketch);
  box-shadow: var(--shadow-soft);
}
.cs-speak {
  color: var(--ink-soft);
  transition: color var(--dur-quick, 150ms) ease;
}
.cs-speak:hover,
.cs-speak--on {
  color: var(--matcha);
}

/* 翻卡入场：从上沿翻下来（rotateX）。 */
@keyframes cs-flip {
  from {
    opacity: 0;
    transform: perspective(700px) rotateX(-72deg);
  }
}
@media (prefers-reduced-motion: reduce) {
  .cs-enter-active {
    animation: cs-fade 150ms ease both;
  }
  .cs-leave-active {
    transition: opacity 120ms ease;
  }
  .cs-leave-to {
    transform: none;
    opacity: 0;
  }
}
@keyframes cs-fade {
  from {
    opacity: 0;
  }
}
</style>
