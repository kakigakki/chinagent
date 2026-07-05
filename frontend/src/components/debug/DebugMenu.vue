<script setup lang="ts">
// Debug 菜单（仅 ?debug=1 挂载，见 App）：左下角 ⚙ 齿轮浮标，点开一个小面板列出
// 设计元素的预览/触发动作，方便反复看动效而不用真打一局。
// 「哑」组件：只渲染按钮 + 上抛 action id，具体动作全由 App 的 onDebugAction 实现
// （App 才有 useChat 全部状态；集中一处便于维护）。z-40 < 庆祝浮层 z-50（触发庆祝会盖住齿轮，符合预期）。
import { ref } from 'vue'

const emit = defineEmits<{ action: [id: string] }>()

const open = ref(false)

// 面板动作清单（id 对应 App onDebugAction 的分派分支）。
const ACTIONS: { id: string; label: string }[] = [
  { id: 'celebrate', label: '🎉 播放通关庆祝' },
  { id: 'preview-cleared', label: '🏁 预览已通关态' },
  { id: 'happy-toggle', label: '😊 舞台 happy 开关' },
  { id: 'error-1', label: '📮 插入示例错题 ×1' },
  { id: 'error-3', label: '📮 插入示例错题 ×3' },
  { id: 'review-preview-2', label: '🎴 预览复习（2 张）' },
  { id: 'review-preview-5', label: '🎴 预览复习（5 张）' },
  { id: 'review-preview-10', label: '🎴 预览复习（10 张）' },
  { id: 'assess-result-preview', label: '🔮 预览测评定档' },
  { id: 'sfx-fanfare', label: '🎺 音效 fanfare（通关）' },
  { id: 'sfx-chime', label: '🔮 音效 chime（测评定档）' },
  { id: 'sfx-ding', label: '🔔 音效 ding（beat 通过）' },
  { id: 'sfx-paper', label: '📃 音效 paper（错题便签）' },
  { id: 'sfx-page', label: '📄 音效 page（场景开场）' },
  { id: 'sfx-stamp', label: '🩹 音效 stamp（复习盖章）' },
  { id: 'sfx-card', label: '🃏 音效 card（换卡）' },
  { id: 'chara-cycle', label: '🎭 立绘态循环' },
]

function fire(id: string) {
  emit('action', id)
}
</script>

<template>
  <div class="fixed bottom-3 left-3 z-40 flex flex-col items-start gap-2">
    <!-- 动作面板（展开时在齿轮上方） -->
    <div
      v-if="open"
      class="debug-panel flex max-h-[70vh] flex-col gap-1 overflow-y-auto rounded-[var(--radius-card)] p-2 text-sm"
    >
      <div class="px-1 pb-1 text-[0.7rem] font-bold uppercase opacity-50">Debug</div>
      <button
        v-for="a in ACTIONS"
        :key="a.id"
        type="button"
        class="debug-item cursor-pointer rounded-[var(--radius-btn)] border-0 bg-transparent px-2 py-1 text-left text-[var(--ink)]"
        @click="fire(a.id)"
      >
        {{ a.label }}
      </button>
    </div>

    <!-- 齿轮浮标：点击开合面板 -->
    <button
      type="button"
      class="debug-gear flex h-10 w-10 cursor-pointer items-center justify-center rounded-full text-lg shadow-[var(--shadow-soft)]"
      :class="{ 'debug-gear--on': open }"
      title="Debug 菜单"
      @click="open = !open"
    >
      ⚙
    </button>
  </div>
</template>

<style scoped>
/* 面板：纸卡 + 手绘描边（派生色留 CSS，结构原子化） */
.debug-panel {
  background: var(--paper-lite);
  border: var(--border-sketch);
  min-width: 12rem;
}
.debug-item {
  transition: background var(--dur-quick, 150ms) ease;
}
.debug-item:hover {
  background: color-mix(in srgb, var(--ink) 8%, transparent);
}
/* 齿轮：纸底手绘描边小圆钮 */
.debug-gear {
  background: var(--paper-lite);
  border: var(--border-sketch);
  transition:
    transform 120ms ease,
    background var(--dur-quick, 150ms) ease;
}
.debug-gear:hover {
  background: var(--paper-deep);
}
.debug-gear--on {
  transform: rotate(45deg);
}
</style>
