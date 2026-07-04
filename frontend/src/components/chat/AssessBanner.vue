<script setup lang="ts">
// onboarding 水平测评横幅（M5 Part C）：对话区顶部一条纸感轻横幅。
// 出现条件由父层（App.vue）控制：还没设过 HSK 且用户已聊 ≥3 句 → 显示，问要不要帮估水平。
// 点「估一下」→ 走 useAssess 的 runAssess（读当前对话，估档结果经 setHskLevel 同步）→
//   成功后横幅切成「你大概是 HSK n（理由）」+ 一个「知道了」收起；失败内联提示 + 可重试。
// 只读对话、只展示——绝不写进 messages/payload（不污染对话上下文）。
import BaseButton from '@/components/base/BaseButton.vue'
import { useAssess } from '@/composables/useAssess'

const { running, result, error, runAssess } = useAssess()

const emit = defineEmits<{
  // 已估出并写档 → 让父层把横幅撤掉（父层的显示条件 hskLevel===null 也会随之变 false）。
  done: []
}>()

async function onAssess() {
  const ok = await runAssess()
  // 成功不立刻撤：先展示「你大概是 HSK n」让用户看到结果；由「知道了」按钮再撤。
  if (!ok) return
}

function onAck() {
  emit('done')
}
</script>

<template>
  <div class="assess-banner font-hand flex items-center gap-3 px-3 py-2 text-sm">
    <!-- 估出结果后：展示档位 + 日语理由 + 「知道了」收起 -->
    <template v-if="result">
      <span class="min-w-0 flex-1">
        你大概是 <b>HSK {{ result.hsk_level }}</b
        ><span class="text-[var(--ink-soft)]">（{{ result.reason }}）</span>
      </span>
      <BaseButton variant="ghost" size="xs" @click="onAck">知道了</BaseButton>
    </template>

    <!-- 还没估：邀请语 + 「估一下」；失败时下面补一行内联错误 -->
    <template v-else>
      <span class="min-w-0 flex-1">
        聊了几句啦，要小梅帮你估一下中文水平吗？
        <span v-if="error" class="block text-[0.8rem] text-[var(--warn)]">{{ error }}</span>
      </span>
      <BaseButton variant="outline" size="sm" :loading="running" @click="onAssess">
        估一下
      </BaseButton>
    </template>
  </div>
</template>

<style scoped>
/* 纸感轻横幅：抹茶淡底 + 手绘描边 + 软影（同 error-note / menu-pop 的 tokens 语汇）。
   派生色（color-mix）与组合影留 CSS，结构/间距/字号已原子化到模板 class。 */
.assess-banner {
  background: color-mix(in srgb, var(--matcha) 8%, var(--paper));
  border: 1.5px solid color-mix(in srgb, var(--matcha) 40%, transparent);
  border-radius: var(--radius-card);
  color: var(--ink);
  box-shadow: var(--shadow-soft);
}
</style>
