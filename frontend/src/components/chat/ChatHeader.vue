<script setup lang="ts">
// 顶部栏（M4.4 瘦身版）：标题 + 操作按钮。
// 场景横幅和「第 i/N 步」进度徽章已迁去舞台（StageView 的信息层）——
// header 只剩 标题 / HSK 档位 / ⚙︎ 设置 / 我的弱点 / 选择场景（或退出场景）。
//
// M4.4 Step 5 / 打磨（Q12 组件自绘）：
// - HSK 下拉 = BaseSelect 自绘纸感下拉（原生 select 弹菜单 OS 渲染没法配纸感，故换掉）；
// - ⚙︎ 面板 = 原生 popover API：Esc 关闭 / 点外关闭(light dismiss) / 焦点管理浏览器全包，
//   面板内点开关不会关面板（light dismiss 只认面板外的点击）——交互行为零手写；
// - 拼音/自动朗读/音效 = BaseToggle 自绘开关，直连 prefs 的 setter（写回 localStorage）。
import { computed, ref } from 'vue'
import { CHARACTERS } from '@/characters'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseSelect from '@/components/base/BaseSelect.vue'
import BaseToggle from '@/components/base/BaseToggle.vue'
import { autoRead, pinyinOn, setAutoRead, setPinyinOn, setSfxOn, sfxOn } from '@/lib/prefs'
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
  openVocab: []
  updateHsk: [level: number | null]
}>()

// HSK 下拉的选项（未设置 + HSK1~6）。value=null 表示未设置。
const hskOptions = computed(() => [
  { value: null as number | null, label: 'HSK 未设置' },
  ...Array.from({ length: 6 }, (_, i) => ({ value: i + 1, label: `HSK ${i + 1}` })),
])

// popover 挂在 top layer、默认居中——打开的瞬间按 ⚙︎ 按钮的位置把它摆到右下角
// （CSS anchor 定位尚未普及，这是兼容性最好的做法；关闭时无需清理）。
const gearBtn = ref<HTMLButtonElement | null>(null)
const popEl = ref<HTMLElement | null>(null)
function onPopToggle(event: Event) {
  if ((event as { newState?: string }).newState !== 'open') return
  const btn = gearBtn.value
  const pop = popEl.value
  if (!btn || !pop) return
  const rect = btn.getBoundingClientRect()
  pop.style.top = `${rect.bottom + 6}px`
  // 右缘对齐按钮右缘，但不许溢出视口（两侧留 8px）
  const left = Math.min(rect.right - pop.offsetWidth, window.innerWidth - pop.offsetWidth - 8)
  pop.style.left = `${Math.max(8, left)}px`
}
</script>

<template>
  <header class="flex items-center justify-between gap-2">
    <!-- min-w-0 + truncate：中文无词边界，被右侧按钮组挤窄时会逐字换行把 header 撑高，
         必须允许收缩并单行截断。副标题在窄屏（<sm）隐藏，只留「小梅」。 -->
    <h1 class="font-hand min-w-0 shrink truncate text-xl font-bold">
      小梅<span class="hidden sm:inline"> · 中文学习伙伴</span>
    </h1>
    <div class="flex shrink-0 items-center gap-1">
      <!-- HSK 自报档位：升降档的基准，存 localStorage，两种模式都能改 -->
      <BaseSelect
        :model-value="hskLevel ?? null"
        :options="hskOptions"
        :disabled="loading"
        aria-label="选择你的中文水平（升降档的基准）"
        @update:model-value="emit('updateHsk', $event)"
      />

      <!-- ⚙︎ 设置：拼音标注 / 自动朗读 / 音效 / 更换老师（原生 popover） -->
      <button ref="gearBtn" class="gear-btn" popovertarget="settings-pop" title="语音、拼音与老师设置">
        ⚙︎
      </button>
      <div id="settings-pop" ref="popEl" popover @toggle="onPopToggle" class="settings-pop">
        <label class="pref-row">
          <span>拼音标注</span>
          <BaseToggle :checked="pinyinOn" @change="setPinyinOn" />
        </label>
        <label class="pref-row">
          <span>自动朗读</span>
          <BaseToggle :checked="autoRead" @change="setAutoRead" />
        </label>
        <label class="pref-row">
          <span>音效</span>
          <BaseToggle :checked="sfxOn" @change="setSfxOn" />
        </label>
        <!-- 更换老师（Q7 插座）：V1 只有小梅——置灰列出，第二位老师到任前敬请期待 -->
        <div class="teacher-sect">
          <div class="mb-1 text-xs opacity-60">更换老师</div>
          <button
            v-for="c in CHARACTERS"
            :key="c.id"
            class="teacher-row"
            disabled
            title="更多老师敬请期待"
          >
            {{ c.name }} · {{ c.tagline }}（敬请期待）
          </button>
        </div>
      </div>

      <BaseButton variant="ghost" size="sm" :disabled="loading" @click="$emit('openWeakness')">
        我的弱点
      </BaseButton>
      <BaseButton variant="ghost" size="sm" :disabled="loading" @click="$emit('openVocab')">
        生词本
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

<style scoped>
/* HSK 下拉已换成 BaseSelect（自绘纸感下拉），原 .hsk-select 化妆样式随之退役。 */

/* ⚙︎ 按钮：ghost 风（BaseButton 的 ghost 是 scoped 样式，这里的原生按钮自备一份） */
.gear-btn {
  border: none;
  background: transparent;
  color: var(--ink);
  font-size: 1rem;
  padding: 0.3rem 0.55rem;
  border-radius: var(--radius-btn);
  cursor: pointer;
  transition: background var(--dur-quick, 150ms) ease;
}
.gear-btn:hover {
  background: color-mix(in srgb, var(--ink) 7%, transparent);
}
.gear-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}

/* 设置面板：纸面板 + 手绘描边。position: fixed + inset 复位——位置由 onPopToggle 摆 */
.settings-pop {
  position: fixed;
  inset: auto;
  margin: 0;
  width: 15rem;
  padding: 0.75rem;
  background: var(--paper);
  border: var(--border-sketch);
  border-radius: var(--radius-card);
  box-shadow: 0 6px 24px rgba(63, 58, 51, 0.18);
  color: var(--ink);
}
/* 打开时轻轻浮起（@starting-style 是渐进增强：不支持的浏览器直接显示，无碍） */
.settings-pop:popover-open {
  opacity: 1;
  transform: translateY(0);
  transition:
    opacity var(--dur-gentle) var(--ease-paper),
    transform var(--dur-gentle) var(--ease-paper);
}
@starting-style {
  .settings-pop:popover-open {
    opacity: 0;
    transform: translateY(6px);
  }
}

/* 面板里的偏好行：文字左、开关右；整行可点（label 原生联动 checkbox） */
.pref-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.3rem 0;
  font-size: 0.9rem;
  cursor: pointer;
}

/* 更换老师区：上边一条淡墨分隔线 */
.teacher-sect {
  margin-top: 0.5rem;
  padding-top: 0.5rem;
  border-top: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
}
.teacher-row {
  display: block;
  width: 100%;
  text-align: left;
  border: none;
  background: transparent;
  color: var(--ink);
  font-size: 0.8rem;
  padding: 0.3rem 0.25rem;
  border-radius: 8px;
}
.teacher-row:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (prefers-reduced-motion: reduce) {
  .settings-pop:popover-open {
    transition: none;
  }
}
</style>
