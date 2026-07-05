<script setup lang="ts">
// 设置项（拼音标注 / 自动朗读 / 音效 + 更换老师）——桌面 ⚙ popover 和手机 burger 菜单共用，
// 一份逻辑两处渲染，避免两份漂移。prefs 是模块级单例，直接 import（不必经 props）。
import { CHARACTERS } from '@/characters'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseToggle from '@/components/base/BaseToggle.vue'
import { useAssess } from '@/composables/useAssess'
import { autoRead, pinyinOn, setAutoRead, setPinyinOn, setSfxOn, sfxOn } from '@/lib/prefs'
import { locale, setLocale, t } from '@/lib/i18n'

// M5 Part C：发起水平测评。点一下打开测评视图（内容列面板 AssessView）——
// 和 onboarding 邀请走同一套 useAssess 单例的 start()；App 的 watcher 负责互斥关掉其它视图。
const { running: assessing, start: startAssess } = useAssess()

// 语言切换（i18n）：JA 默认 / ZH 可选，切换即时生效 + 持久化。
const LANGS = [
  { id: 'ja', label: '日本語' },
  { id: 'zh', label: '中文' },
] as const
</script>

<template>
  <label class="flex cursor-pointer items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>{{ t('settings.pinyin') }}</span>
    <BaseToggle :checked="pinyinOn" @change="setPinyinOn" />
  </label>
  <label class="flex cursor-pointer items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>{{ t('settings.autoRead') }}</span>
    <BaseToggle :checked="autoRead" @change="setAutoRead" />
  </label>
  <label class="flex cursor-pointer items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>{{ t('settings.sfx') }}</span>
    <BaseToggle :checked="sfxOn" @change="setSfxOn" />
  </label>

  <!-- 语言切换（i18n）：JA 默认 / ZH 可选，切换即时生效 + 持久化 -->
  <div class="flex items-center justify-between gap-2 py-[0.3rem] text-[0.9rem]">
    <span>{{ t('settings.language') }}</span>
    <div class="flex gap-1">
      <button
        v-for="l in LANGS"
        :key="l.id"
        type="button"
        class="lang-btn cursor-pointer rounded-[var(--radius-btn)] border-0 px-2 py-[0.15rem] text-[0.8rem]"
        :class="locale === l.id ? 'lang-btn--on' : ''"
        @click="setLocale(l.id)"
      >
        {{ l.label }}
      </button>
    </div>
  </div>

  <!-- 测评水平（M5 Part C）：点一下打开小梅的自适应诊断浮层（逐题问答后定档）。 -->
  <div class="assess-sect mt-2 pt-2">
    <BaseButton
      variant="outline"
      size="sm"
      class="w-full"
      :loading="assessing"
      @click="startAssess"
    >
      {{ t('settings.assessLevel') }}
    </BaseButton>
  </div>

  <!-- 更换老师（Q7 插座）：V1 只有小梅——置灰列出，第二位老师到任前敬请期待 -->
  <div class="teacher-sect mt-2 pt-2">
    <div class="mb-1 text-xs opacity-60">{{ t('settings.changeTeacher') }}</div>
    <button
      v-for="c in CHARACTERS"
      :key="c.id"
      disabled
      :title="t('settings.teacherComingSoon')"
      class="block w-full cursor-not-allowed rounded-lg border-0 bg-transparent px-1 py-[0.3rem] text-left text-[0.8rem] text-[var(--ink)] opacity-50"
    >
      {{ c.name }} · {{ c.tagline }}（{{ t('settings.teacherComingSoon') }}）
    </button>
  </div>
</template>

<style scoped>
/* color-mix 派生色，原子类硬塞不划算，留 CSS（仅这两行分隔边框） */
.teacher-sect,
.assess-sect {
  border-top: 1px solid color-mix(in srgb, var(--ink) 12%, transparent);
}

/* 语言小按钮：未选中透明、选中抹茶实底（派生色/组合态留 CSS） */
.lang-btn {
  background: transparent;
  color: var(--ink-soft);
  transition: background var(--dur-quick, 150ms) ease;
}
.lang-btn:hover {
  background: color-mix(in srgb, var(--ink) 8%, transparent);
}
.lang-btn--on {
  background: var(--matcha);
  color: var(--paper-lite);
}
</style>
