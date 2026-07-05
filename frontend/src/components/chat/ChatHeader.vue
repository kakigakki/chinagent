<script setup lang="ts">
// 顶部栏。桌面（≥lg）= inline 控件行 + ⚙ 设置 popover；手机（<lg）= 标题 + 单个 ☰ burger，
// 点开是纵向菜单（避免窄屏控件溢出/把 header 撑高）。设置项两处共用 SettingsRows。
import { computed, ref } from 'vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseSelect from '@/components/base/BaseSelect.vue'
import SettingsRows from '@/components/chat/SettingsRows.vue'
import { t } from '@/lib/i18n'
import type { Script } from '@/types'

defineProps<{
  activeScript?: Script // 有值 = 场景模式（按钮切成「退出场景」；横幅本体在舞台上）
  loading?: boolean
  hskLevel?: number | null // 用户自报 HSK 档位；null = 未设置
  reviewDue?: number // 到期复习数（>0 时「复习」入口带小徽章）
}>()
const emit = defineEmits<{
  openPicker: []
  exitScript: []
  openWeakness: []
  openVocab: []
  openReview: []
  updateHsk: [level: number | null]
}>()

// HSK 下拉选项（未设置 + HSK1~6）。value=null 表示未设置。
const hskOptions = computed(() => [
  { value: null as number | null, label: t('header.hskUnset') },
  ...Array.from({ length: 6 }, (_, i) => ({ value: i + 1, label: `HSK ${i + 1}` })),
])

// popover 定位：打开瞬间按触发按钮位置摆到其正下方、右缘对齐（CSS anchor 未普及，手动最稳）。
function positionUnder(btn: HTMLElement | null, pop: HTMLElement | null) {
  if (!btn || !pop) return
  const rect = btn.getBoundingClientRect()
  pop.style.top = `${rect.bottom + 6}px`
  const left = Math.min(rect.right - pop.offsetWidth, window.innerWidth - pop.offsetWidth - 8)
  pop.style.left = `${Math.max(8, left)}px`
}

// 桌面 ⚙ 设置 popover
const gearBtn = ref<HTMLButtonElement | null>(null)
const gearPop = ref<HTMLElement | null>(null)
function onGearToggle(e: Event) {
  if ((e as { newState?: string }).newState === 'open') positionUnder(gearBtn.value, gearPop.value)
}

// 手机 ☰ burger 菜单 popover
const burgerBtn = ref<HTMLButtonElement | null>(null)
const burgerPop = ref<HTMLElement | null>(null)
function onBurgerToggle(e: Event) {
  if ((e as { newState?: string }).newState === 'open')
    positionUnder(burgerBtn.value, burgerPop.value)
}
// 菜单里的动作项点了要先关菜单再 emit（否则菜单挡着看不到打开的面板）。
function actFromMenu(fn: () => void) {
  burgerPop.value?.hidePopover()
  fn()
}
</script>

<template>
  <header class="flex items-center justify-between gap-2">
    <!-- min-w-0 + truncate：中文无词边界，被右侧挤窄时会逐字换行把 header 撑高，必须能收缩单行截断。 -->
    <h1 class="font-hand min-w-0 shrink truncate text-xl font-bold">
      小梅
    </h1>

    <!-- ══ 桌面（≥lg）：inline 控件行 ══ -->
    <div class="hidden shrink-0 items-center gap-1 lg:flex">
      <BaseSelect
        :model-value="hskLevel ?? null"
        :options="hskOptions"
        :disabled="loading"
        :aria-label="t('header.hskAria')"
        @update:model-value="emit('updateHsk', $event)"
      />

      <button
        ref="gearBtn"
        class="menu-btn text-base"
        popovertarget="settings-pop"
        :title="t('header.settingsTitle')"
      >
        ⚙︎
      </button>
      <div
        id="settings-pop"
        ref="gearPop"
        popover
        class="menu-pop w-60 p-3"
        @toggle="onGearToggle"
      >
        <SettingsRows />
      </div>

      <BaseButton variant="ghost" size="sm" :disabled="loading" @click="emit('openReview')">
        {{ t('review.entry') }}
        <span v-if="reviewDue" class="rv-badge ml-1 rounded-full px-1.5 text-[0.62rem]">{{ reviewDue }}</span>
      </BaseButton>
      <BaseButton variant="ghost" size="sm" :disabled="loading" @click="emit('openWeakness')">
        {{ t('header.weakness') }}
      </BaseButton>
      <BaseButton variant="ghost" size="sm" :disabled="loading" @click="emit('openVocab')">
        {{ t('header.vocab') }}
      </BaseButton>
      <BaseButton
        v-if="activeScript"
        variant="ghost"
        size="sm"
        :disabled="loading"
        @click="emit('exitScript')"
      >
        {{ t('header.exitScene') }}
      </BaseButton>
      <BaseButton v-else variant="outline" size="sm" :disabled="loading" @click="emit('openPicker')">
        {{ t('header.selectScene') }}
      </BaseButton>
    </div>

    <!-- ══ 手机（<lg）：单个 ☰ burger，点开纵向菜单 ══ -->
    <div class="shrink-0 lg:hidden">
      <button ref="burgerBtn" class="menu-btn text-xl" popovertarget="mobile-menu" :title="t('header.menu')">
        ☰
      </button>
      <!-- 注意：不能加 `flex` 原子类——它是 display:flex，会盖过 popover 关闭时 UA 的
           display:none，导致关了还可见（躺在聊天框后面）。改成只在 :popover-open 时给 flex 布局。 -->
      <div
        id="mobile-menu"
        ref="burgerPop"
        popover
        class="menu-pop menu-pop--col w-56 p-3"
        @toggle="onBurgerToggle"
      >
        <!-- HSK：BaseSelect 的 popover 由 DOM 嵌套 → 算作本菜单的子 popover，不会关掉本菜单 -->
        <div class="flex items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
          <span>{{ t('header.hskLevel') }}</span>
          <BaseSelect
            :model-value="hskLevel ?? null"
            :options="hskOptions"
            :disabled="loading"
            :aria-label="t('header.hskAria')"
            @update:model-value="emit('updateHsk', $event)"
          />
        </div>

        <button class="menu-item" @click="actFromMenu(() => emit('openReview'))">
          {{ t('review.entry') }}<span v-if="reviewDue" class="rv-badge ml-1 rounded-full px-1.5 text-[0.62rem]">{{ reviewDue }}</span>
        </button>
        <button class="menu-item" @click="actFromMenu(() => emit('openWeakness'))">{{ t('header.weakness') }}</button>
        <button class="menu-item" @click="actFromMenu(() => emit('openVocab'))">{{ t('header.vocab') }}</button>
        <button
          v-if="activeScript"
          class="menu-item"
          @click="actFromMenu(() => emit('exitScript'))"
        >
          {{ t('header.exitScene') }}
        </button>
        <button v-else class="menu-item" @click="actFromMenu(() => emit('openPicker'))">
          {{ t('header.selectScene') }}
        </button>

        <div class="settings-divider mt-1 pt-2">
          <SettingsRows />
        </div>
      </div>
    </div>
  </header>
</template>

<style scoped>
/* 复习到期徽章：砖红实底白字小圆点（派生色/组合留 CSS，结构原子化） */
.rv-badge {
  background: var(--brick);
  color: var(--paper-lite);
}

/* ⚙/☰ 触发按钮：ghost 风——无底无边，hover 一层淡墨、按下 squish。
   （transparent/hover 的 color-mix/active 组合态原子类表达不清爽，留 CSS） */
.menu-btn {
  border: none;
  background: transparent;
  color: var(--ink);
  padding: 0.3rem 0.55rem;
  border-radius: var(--radius-btn);
  cursor: pointer;
  transition: background var(--dur-quick, 150ms) ease;
}
.menu-btn:hover {
  background: color-mix(in srgb, var(--ink) 8%, transparent);
}
.menu-btn:active {
  transform: scale(0.96);
}
.menu-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}

/* 设置/菜单 popover：纸面板 + 手绘描边。fixed + inset 复位，位置由 positionUnder 摆。 */
.menu-pop {
  position: fixed;
  inset: auto;
  margin: 0;
  background: var(--paper);
  border: var(--border-sketch);
  border-radius: var(--radius-card);
  box-shadow: 0 6px 24px rgba(63, 58, 51, 0.18);
  color: var(--ink);
}
.menu-pop:popover-open {
  opacity: 1;
  transform: translateY(0);
  transition:
    opacity var(--dur-gentle) var(--ease-paper),
    transform var(--dur-gentle) var(--ease-paper);
}
/* 手机菜单的纵向 flex 只在打开时给——关闭时交回 UA 的 display:none，菜单才真正消失。 */
.menu-pop--col:popover-open {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
@starting-style {
  .menu-pop:popover-open {
    opacity: 0;
    transform: translateY(6px);
  }
}

/* burger 菜单里的动作行：整行可点、左对齐、hover 淡抹茶 */
.menu-item {
  border: none;
  background: transparent;
  color: var(--ink);
  text-align: left;
  font-size: 0.9rem;
  padding: 0.4rem 0.5rem;
  border-radius: 8px;
  cursor: pointer;
}
.menu-item:hover {
  background: color-mix(in srgb, var(--matcha) 12%, transparent);
}

/* 设置区上边一条淡墨分隔线 */
.settings-divider {
  border-top: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
}

@media (prefers-reduced-motion: reduce) {
  .menu-btn {
    transition: none;
  }
  .menu-btn:active {
    transform: none;
  }
  .menu-pop:popover-open {
    transition: none;
  }
}
</style>
