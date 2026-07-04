<script setup lang="ts">
// 一组纠错卡：跟在对应的对话回合后面展示，带一个「👩‍🏫 小梅的点评」小标题。
// M4.4 Step 3：标题换手写体（老师手写的批注感）；间距略放宽给便签的胶带贴角留位置。
// M4.4 Step 6（design §10/§11）：便签入场全套戏——TransitionGroup name="note" 驱动
// 「落下微弹 + 胶带延迟压上」CSS 动画；enter 钩子里第一张便签触发 sfx.paper()「沙——」
// （纸张贴上的声音；多张只响一次，别吵）；stagger 由内联 --note-delay（80ms/张）错峰落下。
import ErrorCard from './ErrorCard.vue'
import { t } from '@/lib/i18n'
import { paper } from '@/lib/sfx'
import type { ErrorRecord } from '@/types'

defineProps<{ errors: ErrorRecord[] }>()

// 只在这一组便签的「第一张」进场时响一声（胶带压上的瞬间——延迟 ~200ms 对齐 tape-press）。
function onNoteEnter(el: Element) {
  const idx = Number((el as HTMLElement).dataset.noteIdx ?? '0')
  if (idx === 0) window.setTimeout(() => paper(), 200)
}
// 关键：纠错卡是**异步到达**的——ErrorCardList 在错误识别返回后才挂载，卡片作为它的
// 「初始子元素」一起出现。而 TransitionGroup 默认**不给初始子元素跑入场动画**（只动
// 挂载后新增/移除的项）→ 没有 appear 的话动画和 pop() 全哑火。appear + @appear 补上。
// （@appear 用 enter 的 CSS 类与钩子，无需另写 note-appear-*。）
</script>

<template>
  <div class="my-3 space-y-3">
    <p class="font-hand text-sm font-semibold opacity-70">👩‍🏫 {{ t('error.reviewTitle', { n: errors.length }) }}</p>
    <TransitionGroup name="note" appear @appear="onNoteEnter" @enter="onNoteEnter">
      <ErrorCard
        v-for="(e, k) in errors"
        :key="k"
        :error="e"
        :data-note-idx="k"
        :style="{ '--note-delay': `${k * 80}ms` }"
      />
    </TransitionGroup>
  </div>
</template>
