<script setup lang="ts">
// 输入区（M4.4 打磨版）：一张"便笺"——纸底描边圆角的 composer，右下角嵌一枚圆形抹茶
// 「寄出」邮戳（纸飞机）。textarea 用 defineModel 双向绑定。
// Enter 发送、Shift+Enter 换行；发送后**保持输入框 focus**（不 blur，方便连着聊）。
import { nextTick, onMounted, ref, watch } from 'vue'
import { t } from '@/lib/i18n'

const text = defineModel<string>({ required: true })
// disabled：面板打开时禁用（不含 isLoading——回复中仍可继续打字，focus 不丢）。
// loading：小梅回复中，仅让「寄出」邮戳转圈+禁点，textarea 照常可输入。
// placeholder：按模式变（自由聊天 / 测评作答 / 复习作答）；不传就用聊天默认。
const props = withDefaults(defineProps<{ disabled?: boolean; loading?: boolean; placeholder?: string }>(), {
  placeholder: '',
})
const emit = defineEmits<{ send: [] }>()

const inputEl = ref<HTMLTextAreaElement | null>(null)

// 自增高：内容多就长高，最多 4 行，超过 4 行才出滚动条。
// textarea 本身不会自动长高，得手动量 scrollHeight——先归零再设，才量得准。
const MAX_ROWS = 4
function autosize() {
  const el = inputEl.value
  if (!el) return
  el.style.height = 'auto'
  const cs = getComputedStyle(el)
  const lh = parseFloat(cs.lineHeight) || 24
  const padY = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom)
  const maxH = lh * MAX_ROWS + padY
  el.style.height = `${Math.min(el.scrollHeight, maxH)}px`
  el.style.overflowY = el.scrollHeight > maxH ? 'auto' : 'hidden' // 到 4 行才出滚动条
}
onMounted(autosize)
// 内容变化（含发送后清空 → 缩回 1 行）时重新量高。
watch(text, () => nextTick(autosize))

// 发送（Enter 或点邮戳都走这里）：发完把焦点还给输入框——点按钮会夺走 focus，这里抢回来。
function doSend() {
  emit('send')
  nextTick(() => inputEl.value?.focus())
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    doSend()
  }
}
</script>

<template>
  <footer
    class="composer flex items-end gap-1 rounded-[var(--radius-card)] bg-[#fffdf8] pt-[0.35rem] pr-[0.4rem] pb-[0.35rem] pl-[0.3rem] shadow-[0_3px_12px_rgba(63,58,51,0.12)]"
    :class="{ 'composer--disabled': disabled }"
  >
    <textarea
      ref="inputEl"
      v-model="text"
      :disabled="disabled"
      rows="1"
      class="composer-input flex-1 resize-none overflow-y-hidden border-0 px-[0.55rem] py-[0.35rem] text-[var(--ink)]"
      :placeholder="placeholder || t('chat.placeholder')"
      @keydown="onKeydown"
    />
    <!-- 寄出邮戳：圆形抹茶按钮 + 纸飞机。空/回复中/面板开 → 禁用。 -->
    <button
      class="send-stamp inline-flex h-[2.4rem] w-[2.4rem] shrink-0 cursor-pointer items-center justify-center rounded-full border-0 bg-[var(--matcha)] text-[#fffdf8] shadow-[var(--shadow-soft)]"
      :disabled="disabled || loading || !text.trim()"
      :title="loading ? t('chat.replying') : t('chat.send')"
      @click="doSend"
    >
      <span v-if="loading" class="send-spinner h-[1.05rem] w-[1.05rem] rounded-full" aria-hidden="true" />
      <svg v-else viewBox="0 0 24 24" class="send-plane h-[1.15rem] w-[1.15rem] translate-x-[1px]" aria-hidden="true">
        <path
          d="M3.2 11.3 20 4.2c.7-.3 1.4.4 1.1 1.1l-7.1 16.8c-.3.7-1.3.6-1.5-.1l-1.9-6.2a1 1 0 0 0-.6-.6l-6.2-1.9c-.7-.2-.8-1.2-.1-1.5Z"
          fill="currentColor"
        />
      </svg>
      <span class="sr-only">{{ t('chat.send') }}</span>
    </button>
  </footer>
</template>

<style scoped>
/* composer：一张便笺——**近白暖纸**（比奶油色页底/咖啡馆背景更亮，才读得出是张卡片）
   + 清晰描边 + 卡片圆角 + 浮起阴影；聚焦时描边染抹茶 + 光晕。
   （之前用 --paper + 14% 淡墨边，和同色背景糊在一起，看着不像便签——加大对比。） */
.composer {
  border: 1.5px solid color-mix(in srgb, var(--ink) 22%, transparent);
  transition:
    border-color var(--dur-quick, 150ms) ease,
    box-shadow var(--dur-quick, 150ms) ease;
}
.composer:focus-within {
  border-color: var(--matcha);
  box-shadow: 0 3px 14px color-mix(in srgb, var(--matcha) 22%, transparent);
}
.composer--disabled {
  opacity: 0.55;
}

/* 输入本体：透明无边（外面那张便笺已经是容器），只管排版 */
.composer-input {
  /* 横格纹：一眼读成"信纸/备忘录"而不是"输入框"——这是便签的招牌信号。
     线周期 = line-height（1.5em），文字正好落在横线上；background-attachment: local
     让格纹随内容一起滚动（超 4 行滚动时线不会错位）。 */
  background-image: repeating-linear-gradient(
    to bottom,
    transparent 0,
    transparent calc(1.5em - 1px),
    color-mix(in srgb, var(--ink) 11%, transparent) calc(1.5em - 1px),
    color-mix(in srgb, var(--ink) 11%, transparent) 1.5em
  );
  background-attachment: local;
  background-position: 0 0.5em; /* 下移半行，让横线落在文字下缘（不穿过字） */
  font: inherit; /* 继承便笺字体，无干净原子等价，留 CSS（边框/字色/内距/overflow 已原子化） */
  line-height: 1.5; /* 必须在 font:inherit 之后：格纹周期与 autosize 量高都依赖它，不外移到 class（会被 font 简写覆写） */
}
.composer-input:focus {
  outline: none;
}
.composer-input::placeholder {
  color: color-mix(in srgb, var(--ink) 42%, transparent);
}

/* 寄出邮戳：圆形抹茶实底 + 纸飞机白 icon（结构/尺寸/圆角/底色/字色/影已原子化）；
   transition + hover/active/disabled/focus-visible 组合态留 CSS */
.send-stamp {
  transition:
    transform 100ms ease,
    background var(--dur-quick, 150ms) ease,
    opacity var(--dur-quick, 150ms) ease;
}
.send-stamp:hover:not(:disabled) {
  background: color-mix(in srgb, var(--matcha) 88%, var(--ink));
}
.send-stamp:active:not(:disabled) {
  transform: scale(0.9) rotate(-8deg); /* 盖章的手感 */
}
.send-stamp:disabled {
  opacity: 0.4;
  cursor: not-allowed;
  box-shadow: none;
}
.send-stamp:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
/* 回复中的转圈（替代纸飞机）：尺寸/圆角已原子化；派生色描边 + 动画留 CSS */
.send-spinner {
  border: 2px solid color-mix(in srgb, #fffdf8 45%, transparent);
  border-top-color: #fffdf8;
  animation: send-spin 0.7s linear infinite;
}
@keyframes send-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .send-stamp,
  .composer {
    transition: none;
  }
  .send-stamp:active:not(:disabled) {
    transform: none;
  }
  .send-spinner {
    animation-duration: 1.6s;
  }
}
</style>
