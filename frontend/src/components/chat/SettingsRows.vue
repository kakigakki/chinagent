<script setup lang="ts">
// 设置项（拼音标注 / 自动朗读 / 音效 + 更换老师）——桌面 ⚙ popover 和手机 burger 菜单共用，
// 一份逻辑两处渲染，避免两份漂移。prefs 是模块级单例，直接 import（不必经 props）。
import { CHARACTERS } from '@/characters'
import BaseToggle from '@/components/base/BaseToggle.vue'
import { autoRead, pinyinOn, setAutoRead, setPinyinOn, setSfxOn, sfxOn } from '@/lib/prefs'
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
/* color-mix 派生色，原子类硬塞不划算，留 CSS（仅这一行边框） */
.teacher-sect {
  border-top: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
}
</style>
