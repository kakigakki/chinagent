<script setup lang="ts">
// 舞台组件（M4.4 核心）：「角色在场的对话舞台」。四层解剖——
//   [背景层] 场景图（assets/scenes/<script_id>.* 即插即用）→ 默认 kissaten 图 → CSS 渐变+剪影兜底
//   [角色层] 立绘 or SVG 占位角色（PlaceholderChara），底部对齐，三态动效
//   [台词层] 底部字幕条：最新一条 assistant 消息（舞台是同步 reveal 的第一现场）
//   [信息层] 左上角色名牌；场景模式右上 场景名+「第 i/N 步」徽章（从 ChatHeader 迁入）
//
// 状态机只**消费**既有 refs，不改 useChat/useAudio 任何语义（后端零改动铁律的前端版）：
//   isLoading → thinking；useAudio.speaking 非空 → speaking；其余 → idle。
// happy 差分（07-05 接入）：脚本通关 / 已通关态由外部传 happy=true → 切 happy 立绘；
//   debugState prop 供 Debug 菜单强制预览某一态（优先级最高）。
import { computed, ref } from 'vue'
import PlaceholderChara from './PlaceholderChara.vue'
import { activeCharacter, type CharaState } from '@/characters'
import BaseBadge from '@/components/base/BaseBadge.vue'
import BaseDots from '@/components/base/BaseDots.vue'
import { useAudio } from '@/composables/useAudio'
import { t } from '@/lib/i18n'
import { dispTitle } from '@/lib/scriptDisplay'
import type { ChatMessage, Script } from '@/types'

const props = defineProps<{
  messages: ChatMessage[]
  isLoading: boolean
  activeScript?: Script
  beatIndex?: number | null
  // 通关 / 已通关时 = true → 小梅切 happy 立绘（正反馈的角色表情）。
  happy?: boolean
  // Debug 菜单强制指定的立绘状态（预览各态）；非空时覆盖一切。null = 不覆盖。
  debugState?: CharaState | null
  // 外部强制折叠（移动端进测评/复习时腾竖向空间给卡牌）；桌面端无视折叠、永远全尺寸。
  forceCollapse?: boolean
}>()

const chara = activeCharacter
// 角色 tagline 走 i18n（名牌/迷你条渲染处）。key = character.<id>.tagline；
// 名字 chara.name 是专名（小梅），保留原样不本地化。
const charaTagline = computed(() => t('character.' + chara.value.id + '.tagline'))

// ── 状态机：既有 refs 的纯映射 + 两层外部覆盖（debug 最高、happy 其次）──────
const { speaking } = useAudio()
const state = computed<CharaState>(() => {
  if (props.debugState) return props.debugState // Debug 预览：强制某一态
  if (props.happy) return 'happy' // 通关正反馈：开心
  if (props.isLoading) return 'thinking'
  if (speaking.value) return 'speaking'
  return 'idle'
})

// 立绘：placeholder 角色走 SVG 占位；有真图时缺差分拿 idle 兜底。
const charaImg = computed(() => {
  const c = chara.value
  if (c.placeholder) return null
  return c.images[state.value] || c.images.idle || null
})

// ── 台词层：最新一条 assistant 消息 ──────────────────────────
// hidden 中（自动朗读在等 TTS）显示等待动画；reveal 的瞬间（hidden→false）
// 字幕与聊天气泡**同时**出现——纯外部读取 hidden 标记，不碰 useChat 内部。
const lastAssistant = computed<ChatMessage | null>(() => {
  for (let i = props.messages.length - 1; i >= 0; i--) {
    if (props.messages[i].role === 'assistant') return props.messages[i]
  }
  return null
})
const subtitleWaiting = computed(() => {
  const m = lastAssistant.value
  return !!m && (m.hidden === true || m.content === '')
})
const subtitleText = computed(() => {
  const m = lastAssistant.value
  return m && !m.hidden ? m.content : ''
})

// ── 信息层：场景进度文案（原 ChatHeader 的逻辑原样迁入） ──────
const progressText = computed(() => {
  if (!props.activeScript || props.beatIndex == null) return null
  const total = props.activeScript.beats.length
  return props.beatIndex >= total
    ? t('stage.wrapUp')
    : t('stage.step', { i: props.beatIndex + 1, total })
})

// ── 背景层：约定路径解析 ─────────────────────────────────────
// 图放进 src/assets/scenes/<script_id>.{jpg,png,webp} 即生效；场景无图用默认
// kissaten 图；连默认图都没有（P0 现状）→ CSS 渐变 + 喫茶店剪影兜底。
const sceneFiles = import.meta.glob('@/assets/scenes/*.{jpg,jpeg,png,webp}', {
  eager: true,
  import: 'default',
}) as Record<string, string>
function sceneImage(id: string): string | null {
  return Object.entries(sceneFiles).find(([path]) => path.includes(`/scenes/${id}.`))?.[1] ?? null
}
const sceneUrl = computed(
  () => (props.activeScript ? sceneImage(props.activeScript.id) : null) ?? sceneImage('kissaten'),
)

// ── 移动端折叠（<lg 专用；桌面永远全尺寸，折叠按钮也藏掉） ──────
const COLLAPSE_KEY = 'chinagent_stage_collapsed'
const userCollapsed = ref(localStorage.getItem(COLLAPSE_KEY) === '1')
// 实际折叠 = 用户手动折叠 或 外部强制（测评/复习时）。
const collapsed = computed(() => userCollapsed.value || !!props.forceCollapse)
function toggleCollapsed() {
  userCollapsed.value = !userCollapsed.value
  localStorage.setItem(COLLAPSE_KEY, userCollapsed.value ? '1' : '0')
}
</script>

<template>
  <section
    class="stage relative w-full overflow-hidden rounded-[var(--radius-card)] bg-[var(--paper-deep)] shadow-[var(--shadow-soft)] lg:h-full lg:rounded-none lg:shadow-none"
    :class="collapsed ? 'h-24' : 'h-[30vh]'"
    :style="{ '--chara-accent': chara.accent }"
  >
    <!-- ══ 迷你条（<lg 且已折叠）：头像 + 一行台词 ══ -->
    <div class="h-full items-center gap-3 px-3" :class="collapsed ? 'flex lg:hidden' : 'hidden'">
      <div class="mini-avatar h-16 w-16 shrink-0 overflow-hidden rounded-full">
        <img v-if="charaImg" :src="charaImg" class="h-full w-full object-cover object-top" alt="" />
        <PlaceholderChara v-else :state="state" />
      </div>
      <div class="min-w-0 flex-1">
        <div class="font-hand text-sm font-bold">{{ chara.name }}</div>
        <p class="truncate text-sm" :style="{ color: 'var(--ink-soft)' }">
          <BaseDots v-if="subtitleWaiting" size="xs" class="opacity-70" />
          <template v-else>{{ subtitleText || charaTagline }}</template>
        </p>
      </div>
      <button class="stage-btn cursor-pointer rounded-[var(--radius-btn)] border-0 bg-transparent px-[0.5rem] py-[0.15rem] text-[0.8rem] text-[var(--ink)]" :title="t('stage.expand')" @click="toggleCollapsed">▾ {{ t('stage.expand') }}</button>
    </div>

    <!-- ══ 完整舞台（折叠时在 <lg 隐藏，桌面永远显示） ══ -->
    <div class="h-full" :class="collapsed ? 'hidden lg:block' : 'block'">
      <!-- [背景层] 场景切换交叉淡化（design §10：新旧两层同时绝对定位各自 fade） -->
      <Transition name="stagefade">
        <div :key="sceneUrl ?? 'default'" class="absolute inset-0">
          <img v-if="sceneUrl" :src="sceneUrl" class="h-full w-full object-cover" alt="" />
          <div v-else class="stage-bg h-full w-full">
            <!-- 占位剪影：窗光 + 绿植 + 大圆桌沿（喫茶店的下午） -->
            <svg
              class="h-full w-full"
              viewBox="0 0 800 450"
              preserveAspectRatio="xMidYMax slice"
              aria-hidden="true"
            >
              <circle cx="640" cy="110" r="95" fill="#f3e3b8" opacity="0.55" />
              <g opacity="0.45" fill="#7a9b7e">
                <rect x="86" y="290" width="8" height="80" rx="4" fill="#8b6f52" />
                <circle cx="90" cy="262" r="34" />
                <circle cx="64" cy="290" r="24" />
                <circle cx="116" cy="286" r="26" />
              </g>
              <path d="M62 366 h56 l-8 42 h-40 Z" fill="#b98a5e" opacity="0.55" />
              <ellipse cx="400" cy="478" rx="470" ry="92" fill="#d8bc92" />
              <ellipse cx="400" cy="486" rx="470" ry="92" fill="#c9a97e" />
            </svg>
          </div>
        </div>
      </Transition>

      <!-- [角色层] 底部对齐。桌面端只占左侧区域（right-[46%] 让开右边的聊天纸面），
           小梅居中在自己那半边、站在共享咖啡馆场景里——不再是"空盒里的一小块"。 -->
      <div
        class="absolute bottom-0 left-0 right-0 top-[15%] flex items-end justify-center lg:right-[46%] lg:top-[8%]"
      >
        <img
          v-if="charaImg"
          :src="charaImg"
          class="stage-chara h-full object-contain"
          :class="`stage-chara--${state}`"
          alt=""
        />
        <PlaceholderChara v-else :state="state" />
      </div>

      <!-- [信息层] 左上名牌 -->
      <div
        class="nameplate font-hand absolute left-3 top-3 rounded-[10px] bg-[var(--chara-accent)] px-3 py-1 text-[1rem] leading-[1.5] text-[#fffdf8] shadow-[var(--shadow-soft)]"
      >
        {{ chara.name }}
        <span class="ml-[2px] text-[0.72rem] opacity-85">{{ charaTagline }}</span>
      </div>
      <!-- [信息层] 场景名+进度徽章+折叠按钮。移动端右上；桌面端移到左侧（名牌下方），
           否则会被右边浮起的聊天纸面盖住。 -->
      <div class="absolute right-2 top-2 flex items-center gap-1 lg:left-3 lg:right-auto lg:top-14">
        <div
          v-if="activeScript"
          class="scene-badge font-hand rounded-full bg-[rgba(250,246,239,0.9)] px-3 py-1 text-sm text-[var(--ink)] shadow-[var(--shadow-soft)]"
        >
          {{ dispTitle(activeScript) }}
          <BaseBadge v-if="progressText" tone="brick" class="ml-1 align-middle">
            {{ progressText }}
          </BaseBadge>
        </div>
        <button
          class="stage-btn cursor-pointer rounded-[var(--radius-btn)] border-0 bg-transparent px-[0.5rem] py-[0.15rem] text-[0.8rem] text-[var(--ink)] lg:hidden"
          :title="t('stage.collapse')"
          @click="toggleCollapsed"
        >
          ▴
        </button>
      </div>

      <!-- [台词层] 底部字幕条：小梅当前句。桌面端隐藏——右边的聊天纸面已完整显示台词，
           舞台上再来一条会和它打架；移动端舞台是独立顶栏、聊天在下方，字幕才有价值。 -->
      <div
        v-if="lastAssistant"
        class="subtitle absolute inset-x-3 bottom-3 rounded-[var(--radius-bubble)] bg-[rgba(250,246,239,0.9)] px-4 py-2 shadow-[var(--shadow-soft)] lg:hidden"
      >
        <p class="font-hand subtitle-text line-clamp-3 leading-[1.6] text-[var(--ink)]">
          <BaseDots v-if="subtitleWaiting" class="opacity-70" />
          <template v-else>{{ subtitleText }}</template>
        </p>
      </div>
    </div>
  </section>
</template>

<style scoped>
/* 舞台外框：手绘描边（移动端 = 顶部独立盒）——底色/圆角/软影已原子化（含 lg: 移除）到模板 class。
   手绘描边 shorthand 与桌面端移除留 CSS。 */
.stage {
  border: var(--border-sketch);
}
/* 桌面端「同桌喫茶」：去掉盒子的边框，让背景铺满整页、立绘无框站在场景里。
   背景层是 absolute inset-0 覆盖，所以 .stage 本身的 paper-deep 底其实看不到，去掉框即可。 */
@media (min-width: 1024px) {
  .stage {
    border: none;
  }
}

/* 舞台上的透明小按钮（展开/折叠）：ghost 风（结构/底/字/圆角已原子化）；
   transition + hover/active/focus-visible 组合态留 CSS */
.stage-btn {
  transition:
    background var(--dur-quick, 150ms) ease,
    transform 100ms ease;
}
.stage-btn:hover {
  background: color-mix(in srgb, var(--ink) 8%, transparent);
}
.stage-btn:active {
  transform: scale(0.96);
}
.stage-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
@media (prefers-reduced-motion: reduce) {
  .stage-btn {
    transition: none;
  }
  .stage-btn:active {
    transform: none;
  }
}

/* 兜底背景：暖奶油 → 浅抹茶的渐变（默认喫茶店内景图到货前顶班） */
.stage-bg {
  background: linear-gradient(180deg, #f7efdf 0%, #efe7d3 55%, #e0e4d2 100%);
}

/* 迷你条头像：小圆窗里也有纸感 */
.mini-avatar {
  background: linear-gradient(180deg, #f7efdf, #e0e4d2);
  border: var(--border-sketch);
}

/* 名牌：角色点缀色的小木牌，手写体 + 轻微歪斜（手作感）——底/字/圆角/影/尺寸已原子化，
   仅歪斜 transform 留 CSS（tagline 全原子化，class 已删）。 */
.nameplate {
  transform: rotate(-2deg);
}

/* 场景徽章：奶油纸小条——手绘描边留 CSS（其余已原子化） */
.scene-badge {
  border: var(--border-sketch);
}

/* 字幕条：半透明纸白，最多 3 行——手绘描边留 CSS（底/圆角/影/line-clamp/字色/行高已原子化） */
.subtitle {
  border: var(--border-sketch);
}

/* 真立绘的三态动效（与 PlaceholderChara 同语义） */
.stage-chara {
  animation: chara-breathe 4s ease-in-out infinite;
  transform-origin: 50% 100%;
}
.stage-chara--speaking {
  animation: chara-bob 0.7s ease-in-out infinite;
}
.stage-chara--thinking {
  animation: none;
  transform: rotate(-2deg);
}
/* happy：通关的开心，比 breathe 更弹一点（轻快上下跳） */
.stage-chara--happy {
  animation: chara-happy 0.6s ease-in-out infinite;
}
@keyframes chara-happy {
  0%,
  100% {
    transform: translateY(0) scale(1);
  }
  50% {
    transform: translateY(-8px) scale(1.02);
  }
}
@keyframes chara-breathe {
  0%,
  100% {
    transform: translateY(0) scale(1);
  }
  50% {
    transform: translateY(-4px) scale(1.012);
  }
}
@keyframes chara-bob {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-3px);
  }
}

/* 动效敏感用户：立绘静止（占位角色在自己组件里同样降级） */
@media (prefers-reduced-motion: reduce) {
  .stage-chara {
    animation: none;
    transform: none;
  }
}
</style>
