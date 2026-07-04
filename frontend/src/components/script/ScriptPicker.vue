<script setup lang="ts">
// 场景选择面板：按 HSK 等级（1→6）分组展示脚本卡片，含 loading / error / 取消。
// 选中某卡片时把脚本 id 透传给父组件（select 事件）。
// M5：分组维度从「category」改成「hsk_level」——难度阶梯更直观；category 只留在卡片上做类型徽章。
// M5 Part B：顶部加「＋ 自己编一个场景」入口——切到同面板内的「创建视图」（v-if 切换，
//   不新开面板）：描述 + 档位 → 生成草稿 → 只读预览 → 保存并使用 / 重新生成 / 取消。
import { computed, ref } from 'vue'
import ScriptCard from './ScriptCard.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseSelect from '@/components/base/BaseSelect.vue'
import { generateScript } from '@/api/scriptApi'
import { t } from '@/lib/i18n'
import { dispGoal, dispIntent, dispRoles, dispTitle } from '@/lib/scriptDisplay'
import type { Script } from '@/types'

const props = defineProps<{
  scripts: Script[]
  loading?: boolean
  error?: string | null
  hskLevel?: number | null // 生成默认档（用户当前水平），没设过就用中间档
  completions?: Record<string, number> // {脚本 id: 通关次数}——卡片「已通关 ✓」徽章用
}>()
const emit = defineEmits<{
  select: [id: string]
  cancel: []
  save: [script: Script] // 保存确认后的草稿（父组件调 saveScript + reload + startScript）
  delete: [id: string] // 删自定义脚本（父组件调 deleteScript + reload）
}>()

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

// ── 创建视图 ────────────────────────────────────────────────────
// view：'list' 选场景 | 'create' 自建（表单 + 预览同视图，靠 draft 是否有值切）。
const view = ref<'list' | 'create'>('list')
const description = ref('')
const level = ref<number>(props.hskLevel ?? 3) // 默认取用户当前档，没设过用 HSK3
const draft = ref<Script | null>(null) // 生成的草稿（有值 = 进预览态）
const busy = ref(false) // 生成/保存中
const createError = ref<string | null>(null)

const HSK_OPTIONS = [1, 2, 3, 4, 5, 6].map((n) => ({ value: n, label: `HSK ${n}` }))

function openCreate() {
  view.value = 'create'
  description.value = ''
  level.value = props.hskLevel ?? 3
  draft.value = null
  createError.value = null
}

function backToList() {
  view.value = 'list'
  draft.value = null
  createError.value = null
}

// 生成草稿（表单「生成」/ 预览「重新生成」都走这里）。
async function onGenerate() {
  const desc = description.value.trim()
  if (!desc || busy.value) return
  busy.value = true
  createError.value = null
  try {
    draft.value = await generateScript(desc, level.value)
  } catch (e) {
    createError.value = t('script.generateFailed', {
      msg: e instanceof Error ? e.message : String(e),
    })
  } finally {
    busy.value = false
  }
}

// 保存并使用：把草稿交给父组件落库（父组件 saveScript → reload → startScript）。
async function onSave() {
  if (!draft.value || busy.value) return
  emit('save', draft.value)
}
</script>

<template>
  <main class="paper-panel flex-1 overflow-y-auto p-4">
    <!-- ── 列表视图 ── -->
    <template v-if="view === 'list'">
      <div class="mb-3 flex items-center justify-between">
        <h2 class="font-hand text-lg font-semibold">{{ t('script.pickerTitle') }}</h2>
        <BaseButton variant="ghost" size="xs" @click="$emit('cancel')">{{ t('common.cancel') }}</BaseButton>
      </div>

      <!-- 自建入口 -->
      <BaseButton variant="outline" size="sm" class="mb-4 w-full" @click="openCreate">
        {{ t('script.create') }}
      </BaseButton>

      <p v-if="loading" class="opacity-60">{{ t('common.loading') }}</p>
      <p v-else-if="error" class="text-warn">{{ t('script.loadFailed', { error }) }}</p>

      <div v-for="[lvl, items] in grouped" :key="lvl" class="mb-4">
        <h3 class="mb-2 text-sm font-bold opacity-70">HSK {{ lvl }}</h3>
        <div class="grid gap-2">
          <ScriptCard
            v-for="s in items"
            :key="s.id"
            :script="s"
            :times-completed="props.completions?.[s.id]"
            @select="$emit('select', $event)"
            @delete="$emit('delete', $event)"
          />
        </div>
      </div>
    </template>

    <!-- ── 创建视图（表单 or 预览） ── -->
    <template v-else>
      <div class="mb-3 flex items-center justify-between">
        <h2 class="font-hand text-lg font-semibold">{{ t('script.createTitle') }}</h2>
        <BaseButton variant="ghost" size="xs" @click="backToList">{{ t('common.back') }}</BaseButton>
      </div>

      <!-- 表单态（还没生成草稿） -->
      <template v-if="!draft">
        <label class="mb-1 block text-sm font-semibold opacity-80">{{ t('script.createPrompt') }}</label>
        <textarea
          v-model="description"
          rows="3"
          maxlength="200"
          class="create-input mb-3 w-full resize-none rounded-[var(--radius-card)] px-3 py-2 text-[var(--ink)]"
          :placeholder="t('script.createPlaceholder')"
        />
        <div class="mb-3 flex items-center gap-2">
          <span class="text-sm opacity-70">{{ t('script.difficulty') }}</span>
          <BaseSelect v-model="level" :options="HSK_OPTIONS" :aria-label="t('script.difficultyAria')" />
        </div>

        <p v-if="createError" class="error-note mb-3 px-3 py-2 text-sm">⚠️ {{ createError }}</p>

        <BaseButton
          variant="primary"
          size="sm"
          class="w-full"
          :loading="busy"
          :disabled="!description.trim()"
          @click="onGenerate"
        >
          {{ t('script.generate') }}
        </BaseButton>
      </template>

      <!-- 预览态（草稿已生成，只读展示 + 三个操作） -->
      <template v-else>
        <div class="draft-preview mb-3 rounded-[var(--radius-card)] p-3">
          <p class="font-hand text-base font-semibold">{{ dispTitle(draft) }}</p>
          <p class="mt-1 text-sm opacity-70">🎯 {{ dispGoal(draft) }}</p>
          <p class="mt-1 text-xs opacity-60">🎭 {{ dispRoles(draft) }}</p>

          <template v-if="draft.target_points.length">
            <p class="mt-2 text-xs font-semibold opacity-70">{{ t('script.targetPoints') }}</p>
            <div class="mt-1 flex flex-wrap gap-1">
              <span
                v-for="(p, i) in draft.target_points"
                :key="i"
                class="chip rounded-[8px] px-2 py-[0.1rem] text-xs"
                >{{ p }}</span
              >
            </div>
          </template>

          <template v-if="draft.beats.length">
            <p class="mt-2 text-xs font-semibold opacity-70">{{ t('script.beats') }}</p>
            <ol class="mt-1 list-decimal space-y-[0.15rem] pl-5 text-xs opacity-70">
              <li v-for="(b, i) in draft.beats" :key="i">{{ dispIntent(b) }}</li>
            </ol>
          </template>

          <p class="mt-2 text-xs opacity-60">✅ {{ draft.success }}</p>
        </div>

        <p v-if="createError" class="error-note mb-3 px-3 py-2 text-sm">⚠️ {{ createError }}</p>

        <div class="flex flex-wrap gap-2">
          <BaseButton variant="primary" size="sm" :loading="busy" @click="onSave">
            {{ t('script.saveAndUse') }}
          </BaseButton>
          <BaseButton variant="neutral" size="sm" :disabled="busy" @click="onGenerate">
            {{ t('script.regenerate') }}
          </BaseButton>
          <BaseButton variant="ghost" size="sm" :disabled="busy" @click="draft = null">
            {{ t('common.cancel') }}
          </BaseButton>
        </div>
      </template>
    </template>
  </main>
</template>

<style scoped>
/* 描述输入：便笺纸底 + 手绘描边，聚焦染抹茶（呼应 ChatInput 的信纸风） */
.create-input {
  background: var(--paper);
  border: var(--border-sketch);
  transition: border-color var(--dur-quick, 150ms) ease;
  font: inherit;
}
.create-input:focus {
  outline: none;
  border-color: var(--matcha);
}
.create-input::placeholder {
  color: color-mix(in srgb, var(--ink) 42%, transparent);
}

/* 草稿预览卡：淡抹茶纸底框起来，与列表卡片区分 */
.draft-preview {
  background: color-mix(in srgb, var(--matcha) 6%, var(--paper));
  border: var(--border-sketch);
}

/* 练习点 chip：淡蜜底小签 */
.chip {
  background: color-mix(in srgb, var(--honey) 20%, var(--paper));
  color: color-mix(in srgb, var(--honey) 70%, var(--ink));
}

/* 内联错误便签（与 App.vue .error-note 同款，局部复刻一份，零裸色值） */
.error-note {
  background: color-mix(in srgb, var(--warn) 10%, var(--paper));
  border: 1.5px solid color-mix(in srgb, var(--warn) 45%, transparent);
  border-radius: var(--radius-card);
  color: var(--warn);
}
</style>
