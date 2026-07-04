<script setup lang="ts">
// 设置项（拼音标注 / 自动朗读 / 音效 + 更换老师）——桌面 ⚙ popover 和手机 burger 菜单共用，
// 一份逻辑两处渲染，避免两份漂移。prefs 是模块级单例，直接 import（不必经 props）。
import { CHARACTERS } from '@/characters'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseToggle from '@/components/base/BaseToggle.vue'
import { useAssess } from '@/composables/useAssess'
import { autoRead, pinyinOn, setAutoRead, setPinyinOn, setSfxOn, sfxOn } from '@/lib/prefs'

// M5 Part C：主动重测水平。读当前对话估档（结果经 setHskLevel 同步），和 onboarding
// 横幅走同一套 useAssess 单例——不管从横幅还是这里触发，状态/结果/提示都一致。
const { running: assessing, result: assessResult, error: assessError, canAssess, runAssess } =
  useAssess()
</script>

<template>
  <label class="flex cursor-pointer items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>拼音标注</span>
    <BaseToggle :checked="pinyinOn" @change="setPinyinOn" />
  </label>
  <label class="flex cursor-pointer items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>自动朗读</span>
    <BaseToggle :checked="autoRead" @change="setAutoRead" />
  </label>
  <label class="flex cursor-pointer items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>音效</span>
    <BaseToggle :checked="sfxOn" @change="setSfxOn" />
  </label>

  <!-- 测评水平（M5 Part C）：读当前对话估 HSK 档 → setHskLevel 同步。
       聊够（≥3 句）才可点；不够时给提示。估完在下面展示「你大概是 HSK n（理由）」。 -->
  <div class="assess-sect mt-2 pt-2">
    <BaseButton
      variant="outline"
      size="sm"
      class="w-full"
      :loading="assessing"
      @click="runAssess"
    >
      测评我的水平
    </BaseButton>
    <p v-if="assessResult" class="mt-1 text-[0.78rem] leading-snug">
      你大概是 <b>HSK {{ assessResult.hsk_level }}</b
      ><span class="text-[var(--ink-soft)]">（{{ assessResult.reason }}）</span>
    </p>
    <p v-else-if="assessError" class="mt-1 text-[0.78rem] text-[var(--warn)]">{{ assessError }}</p>
    <p v-else-if="!canAssess" class="mt-1 text-[0.75rem] text-[var(--ink-soft)]">
      先跟小梅聊几句再测哦
    </p>
  </div>

  <!-- 更换老师（Q7 插座）：V1 只有小梅——置灰列出，第二位老师到任前敬请期待 -->
  <div class="teacher-sect mt-2 pt-2">
    <div class="mb-1 text-xs opacity-60">更换老师</div>
    <button
      v-for="c in CHARACTERS"
      :key="c.id"
      disabled
      title="更多老师敬请期待"
      class="block w-full cursor-not-allowed rounded-lg border-0 bg-transparent px-1 py-[0.3rem] text-left text-[0.8rem] text-[var(--ink)] opacity-50"
    >
      {{ c.name }} · {{ c.tagline }}（敬请期待）
    </button>
  </div>
</template>

<style scoped>
/* color-mix 派生色，原子类硬塞不划算，留 CSS（仅这两行分隔边框） */
.teacher-sect,
.assess-sect {
  border-top: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
}
</style>
