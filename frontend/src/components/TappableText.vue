<script setup lang="ts">
// 可点词文本（M4.6）：小梅消息的新渲染器，把一条中文回复切成「可点的词」。
// 点一个词 → 弹层显示 拼音 + 语境日语义（"在这句里的意思"）+「加入生词本」。
//
// 与拼音注音（M3.5 PinyinText）**共存**的关键：/segment 一次返回「分词 + 每词拼音」，
// 所以这里既能按词切分（可点），又能在 pinyinOn 时给每个词套 <ruby> 注音——两功能不打架。
// （PinyinText 是逐字注音，TappableText 是逐词；小梅气泡改用后者，见 MessageBubble 注释。）
//
// 三条铁律核对：分词/查义/翻译产出全在展示层，绝不写回 message 或下一轮 payload
// （本组件只读 props.text，不 emit 任何东西回 useChat）。
//
// popover 用原生 API（Esc 关 / 点外关 / top-layer 白送），定位仿 BaseSelect 的 onToggle 手摆——
// **绝不给 popover 加常开 display（如 flex）**：那会破坏关闭隐藏（M4.4 血泪教训）。
import { ref, watch } from 'vue'
import { addVocab } from '@/api/vocabApi'
import { define, segment } from '@/api/translateApi'
import { pinyinOn } from '@/lib/prefs'
import { t } from '@/lib/i18n'
import type { SegmentToken, WordDef } from '@/types'

const props = defineProps<{ text: string }>()

const tokens = ref<SegmentToken[] | null>(null) // null = 还没分词（显示纯文本兜底）

// 每个实例一个唯一 popover id（一屏多条消息 = 多个 TappableText）。
const popId = `def-pop-${(Math.random() * 1e6) | 0}`
const popEl = ref<HTMLElement | null>(null)

// 弹层里查义的状态（点词时填）。
const defLoading = ref(false)
const defError = ref(false)
const activeDef = ref<WordDef | null>(null)
const added = ref(false) // 「加入生词本」点过了吗（本次弹层内）
const adding = ref(false)

// text 变化就重新分词（immediate：首次挂载也拉）。防抖 300ms 同 PinyinText——
// 流式回复期间 content 每来一个 chunk 都变，不防抖会对 /segment 连环轰炸。
let debounceTimer: ReturnType<typeof setTimeout> | undefined
watch(
  () => props.text,
  (text) => {
    clearTimeout(debounceTimer)
    tokens.value = null
    if (!text) return
    debounceTimer = setTimeout(async () => {
      try {
        const result = await segment(text)
        // 异步回来时 text 可能又变了——只接受还新鲜的结果。
        if (props.text === text) tokens.value = result
      } catch {
        // 分词失败就保持纯文本显示，不打扰用户。
      }
    }, 300)
  },
  { immediate: true },
)

// 点一个词 → 打开弹层并查义。context = 整条消息（语境义靠它）。
async function onTapWord(word: string, event: MouseEvent) {
  // 先摆位再开：把弹层放到被点词下方（定位仿 BaseSelect.onToggle）。
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const pop = popEl.value
  if (!pop) return
  // 重置弹层状态
  defLoading.value = true
  defError.value = false
  activeDef.value = null
  added.value = false
  pop.showPopover()
  // showPopover 后弹层已在 top-layer、可测宽度，再定位。
  pop.style.top = `${rect.bottom + 6}px`
  const left = Math.min(rect.left, window.innerWidth - pop.offsetWidth - 8)
  pop.style.left = `${Math.max(8, left)}px`

  try {
    activeDef.value = await define(word, props.text)
  } catch {
    defError.value = true
  } finally {
    defLoading.value = false
  }
}

// 「加入生词本」：把 define 已算好的 pinyin/meaning_ja 一起传、source=clicked，免后端二次 LLM。
async function onAddVocab() {
  const d = activeDef.value
  if (!d || adding.value || added.value) return
  adding.value = true
  try {
    await addVocab(d.word, { source: 'clicked', pinyin: d.pinyin, meaning_ja: d.meaning_ja })
    added.value = true
  } catch {
    // 加词失败：保持按钮可再点，不弹错（弹层里静默；V1 从简）。
  } finally {
    adding.value = false
  }
}
</script>

<template>
  <!-- leading-loose：给 ruby 注音留行高（同 PinyinText）；分词后按词渲染 -->
  <span v-if="tokens" class="whitespace-pre-wrap leading-loose">
    <template v-for="(tok, i) in tokens" :key="i">
      <!-- 可点词（py 非空 = 含汉字）：hover 淡抹茶高亮；pinyinOn 时套 ruby 注音 -->
      <span
        v-if="tok.py"
        class="tap-word cursor-pointer rounded"
        :title="t('chat.lookupToken', { w: tok.t })"
        @click="onTapWord(tok.t, $event)"
      >
        <ruby v-if="pinyinOn"
          >{{ tok.t }}<rt class="select-none text-[0.6em] opacity-70">{{ tok.py }}</rt></ruby
        >
        <template v-else>{{ tok.t }}</template>
      </span>
      <!-- 不可点（标点/外文/空白，py=null）：原样输出 -->
      <template v-else>{{ tok.t }}</template>
    </template>
  </span>
  <!-- 还没分词（或分词失败）：纯文本兜底，保留换行 -->
  <span v-else class="whitespace-pre-wrap">{{ text }}</span>

  <!-- 查义弹层：原生 popover，定位由 onTapWord 手摆（不加常开 display） -->
  <div :id="popId" ref="popEl" popover class="def-pop fixed m-0 inset-auto w-[min(16rem,80vw)] rounded-[var(--radius-card)] p-3">
    <p v-if="defLoading" class="text-sm opacity-60">{{ t('chat.defLoading') }}</p>
    <p v-else-if="defError" class="text-sm text-warn">{{ t('chat.defFailed') }}</p>
    <template v-else-if="activeDef">
      <div class="mb-1 flex items-baseline gap-2">
        <span class="text-base font-semibold">{{ activeDef.word }}</span>
        <span class="text-xs opacity-70">{{ activeDef.pinyin }}</span>
      </div>
      <p class="mb-2 text-sm leading-relaxed">{{ activeDef.meaning_ja }}</p>
      <button
        class="add-vocab-btn cursor-pointer rounded-full px-[0.7rem] py-[0.25rem] text-[0.78rem] text-[var(--matcha)]"
        :disabled="adding || added"
        @click="onAddVocab"
      >
        {{ added ? '✓ 追加済み' : '＋ 生詞本に追加' }}
      </button>
    </template>
  </div>
</template>

<style scoped>
/* 可点词 hover：淡抹茶底提示"这词可点"（伪类 + color-mix，落 scoped CSS） */
.tap-word:hover {
  background: color-mix(in srgb, var(--matcha) 14%, transparent);
}

/* 查义弹层：浮起的纸片卡（同 BaseSelect 菜单手感）——底/描边/软影留 CSS（结构/圆角/内距原子化） */
.def-pop {
  background: var(--paper);
  border: var(--border-sketch);
  box-shadow: 0 6px 24px rgba(63, 58, 51, 0.18);
  color: var(--ink);
}
.def-pop:popover-open {
  opacity: 1;
  transform: translateY(0);
  transition:
    opacity var(--dur-gentle, 220ms) ease,
    transform var(--dur-gentle, 220ms) ease;
}
@starting-style {
  .def-pop:popover-open {
    opacity: 0;
    transform: translateY(-6px);
  }
}

/* 「加入生词本」按钮：抹茶描边小纸片（同 VocabPanel 的 remembered-btn 语言） */
.add-vocab-btn {
  border: 1.5px solid color-mix(in srgb, var(--matcha) 45%, transparent);
  background: color-mix(in srgb, var(--matcha) 8%, var(--paper));
  transition:
    background var(--dur-quick, 150ms) ease,
    transform 100ms ease;
}
.add-vocab-btn:hover:not(:disabled) {
  background: color-mix(in srgb, var(--matcha) 16%, var(--paper));
}
.add-vocab-btn:active:not(:disabled) {
  transform: scale(0.94);
}
.add-vocab-btn:disabled {
  opacity: 0.6;
  cursor: default;
}

@media (prefers-reduced-motion: reduce) {
  .def-pop:popover-open {
    transition: none;
  }
  .add-vocab-btn:active:not(:disabled) {
    transform: none;
  }
}
</style>
