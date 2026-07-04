<script setup lang="ts">
// 生词本面板（M4.5 R5）：与弱点面板同级互斥的第三面板。
// 弱点="小梅记得你犯过的错"（蜂蜜黄·老师批改）；生词="你要主动学的新词"（抹茶绿·要学的）——
// 视觉上用左侧一条抹茶竖条把两者区分开，功能上共用同一套 SRS 掌握度分组（复用引擎的体现）。
//
// 交互：① 手动加词（input + 回车/按钮）② 让小梅推荐（弹出候选，勾选加入）
// ③ 列表按掌握度分组，每行 拼音注音(PinyinText) + 日语释义 + 掌握度徽章 + 🔊 + 删除。
import { computed, ref } from 'vue'
import { addVocab, deleteVocab, reviewVocab, suggestVocab } from '@/api/vocabApi'
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import PinyinText from '@/components/PinyinText.vue'
import { useAudio } from '@/composables/useAudio'
import { MASTERY_ORDER, MASTERY_TONE } from '@/constants/errorTypes'
import { t } from '@/lib/i18n'
import type { MasteryState, VocabCandidate, VocabOut } from '@/types'

const props = defineProps<{
  rows: VocabOut[]
  loading?: boolean
  error?: string | null
  hskLevel?: number | null // 传给推荐接口，让小梅按档位挑词
}>()
// close：关面板；changed：加/删词后请父组件重新拉一遍 /vocab（数据源单一在父）。
const emit = defineEmits<{ close: []; changed: [] }>()

const { speak } = useAudio()

// 按掌握度分组（待复习→巩固中→已掌握），组内保持后端给的顺序（added_at 倒序）。空组不出现。
const grouped = computed(() =>
  MASTERY_ORDER.map((state) => ({
    state,
    items: props.rows.filter((r) => r.mastery_state === state),
  })).filter((g) => g.items.length > 0),
)

// ── 手动加词 ────────────────────────────────────────────────────────
const newWord = ref('')
const adding = ref(false)
const actionError = ref<string | null>(null)

async function onAdd() {
  const word = newWord.value.trim()
  if (!word || adding.value) return
  adding.value = true
  actionError.value = null
  try {
    await addVocab(word)
    newWord.value = ''
    emit('changed') // 让父组件刷新列表（新词已落库）
  } catch (e) {
    actionError.value = e instanceof Error ? e.message : String(e)
  } finally {
    adding.value = false
  }
}

// ── 删除 ────────────────────────────────────────────────────────────
async function onDelete(id: number) {
  actionError.value = null
  try {
    await deleteVocab(id)
    emit('changed')
  } catch (e) {
    actionError.value = e instanceof Error ? e.message : String(e)
  }
}

// ── 记住了（B 兜底）──────────────────────────────────────────────────
// 用户自评已掌握 → 后端推进 SRS（间隔拉长、掌握度进一档）→ 刷新列表看它换组。
const reviewing = ref<number | null>(null)
async function onReviewed(id: number) {
  if (reviewing.value) return
  reviewing.value = id
  actionError.value = null
  try {
    await reviewVocab(id)
    emit('changed')
  } catch (e) {
    actionError.value = e instanceof Error ? e.message : String(e)
  } finally {
    reviewing.value = null
  }
}

// ── 小梅推荐（候选浮层）───────────────────────────────────────────────
// 只返候选、不落库；用户逐个「加入」时才对该词调 addVocab。
const suggestOpen = ref(false)
const suggestLoading = ref(false)
const suggestError = ref<string | null>(null)
const candidates = ref<VocabCandidate[]>([])
const addingWord = ref<string | null>(null) // 正在加入的候选词（按钮 loading）

async function onSuggest() {
  suggestOpen.value = true
  suggestLoading.value = true
  suggestError.value = null
  candidates.value = []
  try {
    candidates.value = await suggestVocab(5, props.hskLevel)
  } catch (e) {
    suggestError.value = e instanceof Error ? e.message : String(e)
  } finally {
    suggestLoading.value = false
  }
}

async function onAddCandidate(c: VocabCandidate) {
  if (addingWord.value) return
  addingWord.value = c.word
  suggestError.value = null
  try {
    await addVocab(c.word)
    // 加过的从候选里移掉（视觉反馈：勾一个少一个）
    candidates.value = candidates.value.filter((x) => x.word !== c.word)
    emit('changed')
  } catch (e) {
    suggestError.value = e instanceof Error ? e.message : String(e)
  } finally {
    addingWord.value = null
  }
}

function masteryLabel(state: MasteryState): string {
  return t('mastery.' + state)
}
</script>

<template>
  <main class="paper-panel vocab-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center justify-between">
      <h2 class="font-hand text-lg font-semibold">📖 {{ t('vocab.title') }}</h2>
      <BaseButton variant="ghost" size="xs" @click="$emit('close')">{{ t('common.close') }}</BaseButton>
    </div>

    <!-- 加词工具条：手动 input（回车提交）+ 让小梅推荐 -->
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <input
        v-model="newWord"
        type="text"
        maxlength="20"
        :placeholder="t('vocab.inputPlaceholder')"
        class="vocab-input min-w-0 flex-1 appearance-none rounded-[var(--radius-btn)] bg-[var(--paper)] px-[0.7rem] py-[0.35rem] text-[0.9rem] leading-[1.4] text-[var(--ink)] shadow-[var(--shadow-soft)]"
        :disabled="adding"
        @keydown.enter="onAdd"
      />
      <BaseButton variant="primary" size="sm" :loading="adding" @click="onAdd">{{ t('vocab.add') }}</BaseButton>
      <BaseButton variant="outline" size="sm" @click="onSuggest">{{ t('vocab.suggest') }}</BaseButton>
    </div>

    <!-- 操作错误（加/删失败）：小提示，不打断列表 -->
    <p v-if="actionError" class="mb-2 text-xs text-warn">{{ t('common.actionFailed') }}：{{ actionError }}</p>

    <!-- 推荐候选浮层：只展示，勾选「加入」才落库 -->
    <div v-if="suggestOpen" class="suggest-box mb-4 rounded-[var(--radius-card)] p-3 shadow-[var(--shadow-soft)]">
      <div class="mb-2 flex items-center justify-between">
        <h3 class="text-sm font-bold opacity-70">{{ t('vocab.suggestTitle') }}</h3>
        <BaseButton variant="ghost" size="xs" @click="suggestOpen = false">{{ t('vocab.collapse') }}</BaseButton>
      </div>
      <p v-if="suggestLoading" class="py-2 text-sm opacity-60">{{ t('vocab.suggestLoading') }}</p>
      <p v-else-if="suggestError" class="py-2 text-sm text-warn">{{ t('vocab.suggestFailed') }}：{{ suggestError }}</p>
      <p v-else-if="candidates.length === 0" class="py-2 text-sm opacity-60">
        {{ t('vocab.suggestEmpty') }}
      </p>
      <div v-else class="grid gap-2">
        <div
          v-for="c in candidates"
          :key="c.word"
          class="candidate-row flex flex-wrap items-center gap-2 rounded-[var(--radius-card)] bg-[var(--paper)] p-2 text-sm"
        >
          <PinyinText :text="c.word" class="font-semibold" />
          <span class="opacity-80">{{ c.meaning_ja }}</span>
          <span class="w-full text-xs opacity-60">{{ c.reason }}</span>
          <BaseButton
            class="ml-auto"
            variant="primary"
            size="xs"
            :loading="addingWord === c.word"
            @click="onAddCandidate(c)"
          >
            {{ t('vocab.add') }}
          </BaseButton>
        </div>
      </div>
    </div>

    <p v-if="loading" class="opacity-60">{{ t('common.loading') }}</p>
    <p v-else-if="error" class="text-warn">{{ t('common.loadFailed') }}：{{ error }}{{ t('common.backendHint') }}</p>

    <!-- 空状态 -->
    <p v-else-if="rows.length === 0" class="py-8 text-center text-sm opacity-60">
      {{ t('vocab.empty') }}
    </p>

    <!-- 按掌握度分组（行入场 stagger：连续行号，30ms/行） -->
    <div v-for="group in grouped" :key="group.state" class="mb-4">
      <h3 class="mb-2 flex items-center gap-2 text-sm font-bold opacity-70">
        <BaseBadge :tone="MASTERY_TONE[group.state]">{{ masteryLabel(group.state) }}</BaseBadge>
        <span class="opacity-60">{{ t('common.countItems', { n: group.items.length }) }}</span>
      </h3>

      <div class="grid gap-2">
        <div
          v-for="(row, ri) in group.items"
          :key="row.id"
          class="vocab-row stagger-in flex flex-wrap items-center gap-2 rounded-[var(--radius-card)] bg-[var(--paper)] p-3 text-sm shadow-[var(--shadow-soft)]"
          :style="{ '--stagger-i': ri }"
        >
          <!-- 词 + 拼音 ruby（复用 PinyinText，点字也能朗读） -->
          <PinyinText :text="row.word" class="text-base font-semibold" />
          <span class="opacity-80">{{ row.meaning_ja }}</span>
          <BaseBadge :tone="MASTERY_TONE[row.mastery_state]">
            {{ masteryLabel(row.mastery_state) }}
          </BaseBadge>
          <!-- 记住了：仅对还没掌握的词显示；点一下 SRS 前进、换到下一组 -->
          <button
            v-if="row.mastery_state !== 'mastered'"
            class="remembered-btn ml-auto cursor-pointer whitespace-nowrap rounded-full px-[0.6rem] py-[0.2rem] text-[0.78rem] text-[var(--matcha)]"
            :disabled="reviewing === row.id"
            :title="t('vocab.rememberedHint')"
            @click="onReviewed(row.id)"
          >
            ✓ {{ t('vocab.remembered') }}
          </button>
          <button
            class="icon-btn"
            :class="row.mastery_state === 'mastered' ? 'ml-auto' : ''"
            :title="t('vocab.readWord')"
            @click="speak(row.word)"
          >
            🔊
          </button>
          <button class="icon-btn" :title="t('vocab.deleteWord')" @click="onDelete(row.id)">🗑</button>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
/* 生词本整体：左侧一条抹茶竖条，和弱点面板（蜂蜜黄批改）区分——这里是"要学的新词" */
.vocab-panel {
  border-left: 4px solid color-mix(in srgb, var(--matcha) 60%, transparent);
}

/* 加词输入框：仿 HSK 下拉的纸底描边圆角风——手绘描边留 CSS（结构/底/字/圆角/影/内距已原子化） */
.vocab-input {
  border: var(--border-sketch);
}
.vocab-input:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
.vocab-input:disabled {
  opacity: 0.5;
}

/* 推荐候选盒：淡抹茶底的便签，与列表区分——派生底色 + 手绘描边留 CSS（圆角/影已原子化） */
.suggest-box {
  background: color-mix(in srgb, var(--matcha) 8%, var(--paper));
  border: var(--border-sketch);
}
/* 候选行：派生色描边留 CSS（底/圆角已原子化） */
.candidate-row {
  border: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
}

/* 生词条目：纸白小卡（同弱点条目的壳）——手绘描边留 CSS（底/圆角/影已原子化） */
.vocab-row {
  border: var(--border-sketch);
}

/* 「记住了」按钮：抹茶描边的小纸片，点了推进 SRS（是个动作，不是工具）。
   派生色描边/底 + transition + 组合态留 CSS（结构/字色/字号/内距/圆角已原子化）。 */
.remembered-btn {
  border: 1.5px solid color-mix(in srgb, var(--matcha) 45%, transparent);
  background: color-mix(in srgb, var(--matcha) 8%, var(--paper));
  transition:
    background var(--dur-quick, 150ms) ease,
    transform 100ms ease;
}
.remembered-btn:hover:not(:disabled) {
  background: color-mix(in srgb, var(--matcha) 16%, var(--paper));
}
.remembered-btn:active:not(:disabled) {
  transform: scale(0.94);
}
.remembered-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.remembered-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}

/* 🔊 / 🗑 图标按钮：无底无边，hover 一层淡墨（同 gear-btn 的手感） */
.icon-btn {
  border: none;
  background: transparent;
  color: var(--ink);
  font-size: 0.95rem;
  padding: 0.2rem 0.4rem;
  border-radius: var(--radius-btn);
  cursor: pointer;
  transition: background var(--dur-quick, 150ms) ease;
}
.icon-btn:hover {
  background: color-mix(in srgb, var(--ink) 7%, transparent);
}
.icon-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
</style>
