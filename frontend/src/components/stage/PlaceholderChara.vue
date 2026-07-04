<script setup lang="ts">
// SVG 占位角色（M4.4，Q9 工程先行）：立绘到货前的「几何小人」——
// 圆脸 + 抹茶开衫 + 砖红发饰，配色全走 tokens。三态动效与真立绘同一套语义：
//   idle    = 呼吸起伏（4s 循环）
//   thinking = 歪头托腮 + 头顶「…」冒泡
//   speaking = 轻微律动 + 两枚 ♪ 音符上飘
// 立绘 PNG 放进 assets/characters/<id>/ 后 characters/index.ts 自动改用真图，本组件退役。
import type { CharaState } from '@/characters'

defineProps<{ state: CharaState }>()
</script>

<template>
  <div class="chara-wrap" :class="`chara-wrap--${state}`" aria-hidden="true">
    <!-- 思考：头顶浮动的「…」气泡 -->
    <div v-if="state === 'thinking'" class="think-bubble font-hand">…</div>
    <!-- 说话：两枚音符交错上飘 -->
    <template v-if="state === 'speaking'">
      <span class="note note-1">♪</span>
      <span class="note note-2">♪</span>
    </template>

    <svg class="chara" viewBox="0 0 240 300" preserveAspectRatio="xMidYMax meet">
      <!-- 身体：抹茶开衫（腰部以上，底部对齐画框） -->
      <path
        d="M52 300 L52 236 Q52 186 100 182 L140 182 Q188 186 188 236 L188 300 Z"
        fill="var(--matcha)"
      />
      <!-- 领口的奶油衬衫 -->
      <path d="M104 182 L120 206 L136 182 Z" fill="#fbf7f0" />
      <!-- 开衫门襟 + 蜂蜜黄纽扣 -->
      <line x1="120" y1="208" x2="120" y2="300" stroke="rgba(63,58,51,.18)" stroke-width="3" />
      <circle cx="120" cy="230" r="4" fill="var(--honey)" />
      <circle cx="120" cy="256" r="4" fill="var(--honey)" />

      <!-- 托腮的手（仅思考态出现） -->
      <circle
        v-if="state === 'thinking'"
        cx="82"
        cy="170"
        r="14"
        fill="#f7e8d9"
        stroke="rgba(63,58,51,.14)"
        stroke-width="2"
      />

      <!-- 头（思考态由 CSS 旋转整组 = 歪头） -->
      <g class="head">
        <!-- 后发 + 两侧发绺 -->
        <circle cx="120" cy="104" r="64" fill="#6b4a3a" />
        <path d="M58 104 q-6 46 10 64 l10 -14 q-12 -20 -8 -50 Z" fill="#6b4a3a" />
        <path d="M182 104 q6 46 -10 64 l-10 -14 q12 -20 8 -50 Z" fill="#6b4a3a" />
        <!-- 脸 -->
        <circle cx="120" cy="118" r="52" fill="#f7e8d9" />
        <!-- 刘海 -->
        <path
          d="M70 106 Q76 66 120 64 Q164 66 170 106 Q142 90 120 93 Q98 90 70 106 Z"
          fill="#6b4a3a"
        />
        <!-- 发饰：角色点缀色的小花（换角色自动跟色） -->
        <circle cx="162" cy="80" r="7" fill="var(--chara-accent)" />
        <!-- 眼睛 -->
        <circle cx="100" cy="120" r="5" fill="var(--ink)" />
        <circle cx="140" cy="120" r="5" fill="var(--ink)" />
        <!-- 腮红 -->
        <ellipse cx="88" cy="138" rx="9" ry="5" fill="#eab0a0" opacity="0.65" />
        <ellipse cx="152" cy="138" rx="9" ry="5" fill="#eab0a0" opacity="0.65" />
        <!-- 嘴：按状态换（idle 微笑 / happy 大笑 / speaking 半张口 / thinking 小 o 嘴） -->
        <path
          v-if="state === 'idle'"
          d="M108 144 Q120 154 132 144"
          stroke="var(--ink)"
          stroke-width="3"
          fill="none"
          stroke-linecap="round"
        />
        <path v-else-if="state === 'happy'" d="M104 142 Q120 164 136 142 Z" fill="#b25f4f" />
        <ellipse v-else-if="state === 'speaking'" cx="120" cy="148" rx="8" ry="6" fill="#b25f4f" />
        <circle v-else cx="120" cy="148" r="4" fill="#b25f4f" />
      </g>
    </svg>
  </div>
</template>

<style scoped>
.chara-wrap {
  position: relative;
  height: 100%;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

/* idle 呼吸：轻微起伏 + 极小的缩放，以脚底为原点（贴地不飘） */
.chara {
  height: 100%;
  animation: breathe 4s ease-in-out infinite;
  transform-origin: 50% 100%;
}
/* speaking：更快的轻微律动（覆盖呼吸动画） */
.chara-wrap--speaking .chara {
  animation: bob 0.7s ease-in-out infinite;
}
/* thinking：歪头（旋转头组；transform-box 让原点按头自身算，不受 viewBox 坐标干扰） */
.head {
  transform-box: fill-box;
  transform-origin: 50% 90%;
  transition: transform 0.4s ease;
}
.chara-wrap--thinking .head {
  transform: rotate(-8deg);
}

@keyframes breathe {
  0%,
  100% {
    transform: translateY(0) scale(1);
  }
  50% {
    transform: translateY(-4px) scale(1.012);
  }
}
@keyframes bob {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-3px);
  }
}

/* 思考泡「…」：头顶右侧浮动 */
.think-bubble {
  position: absolute;
  top: 2%;
  left: 60%;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(255, 253, 248, 0.92);
  border: var(--border-sketch);
  color: var(--ink-soft);
  font-size: 1.1rem;
  line-height: 1.6;
  animation: think-float 2s ease-in-out infinite;
}
@keyframes think-float {
  0%,
  100% {
    transform: translateY(0);
    opacity: 0.9;
  }
  50% {
    transform: translateY(-6px);
    opacity: 1;
  }
}

/* 音符：从嘴边交错上飘、淡出 */
.note {
  position: absolute;
  top: 20%;
  color: var(--chara-accent);
  font-size: 1.25rem;
  opacity: 0;
  animation: note-rise 1.8s ease-out infinite;
}
.note-1 {
  left: 64%;
}
.note-2 {
  left: 73%;
  font-size: 1rem;
  animation-delay: 0.9s;
}
@keyframes note-rise {
  0% {
    opacity: 0;
    transform: translateY(6px) rotate(0deg);
  }
  25% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translateY(-36px) rotate(14deg);
  }
}

/* 动效敏感用户：全部静止（三态仍靠表情/道具区分，信息不丢） */
@media (prefers-reduced-motion: reduce) {
  .chara,
  .think-bubble,
  .note {
    animation: none;
  }
  .note {
    opacity: 0.85;
  }
  .head {
    transition: none;
  }
}
</style>
