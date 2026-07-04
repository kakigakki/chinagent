<script setup lang="ts">
// 自绘手绘开关（M4.4 Step 5，Q12）：原生 <input type="checkbox"> 打底——
// 键盘（Space/Tab）、无障碍语义全部浏览器白送；视觉 appearance:none 后全自绘：
// 轨道 = 深纸(关)/抹茶(开)，滑块 = 纸白圆点。拼音/自动朗读/音效三处共用。
// 受控用法：:checked 进、change(boolean) 出——和 prefs 的 setter 直接对接。
defineProps<{ checked: boolean; disabled?: boolean }>()
const emit = defineEmits<{ change: [checked: boolean] }>()

function onChange(e: Event) {
  emit('change', (e.target as HTMLInputElement).checked)
}
</script>

<template>
  <input
    type="checkbox"
    class="pswitch relative h-[1.35rem] w-[2.4rem] shrink-0 cursor-pointer appearance-none rounded-[999px]"
    :checked="checked"
    :disabled="disabled"
    @change="onChange"
  />
</template>

<style scoped>
/* 轨道：手绘描边 + 深纸底（关态）+ transition（结构/尺寸/圆角已原子化到模板 class）；
   ::after 滑块 / :checked 开态 / 派生色留 CSS */
.pswitch {
  border: var(--border-sketch);
  background: var(--paper-deep);
  transition: background var(--dur-gentle, 220ms) ease;
}
/* 滑块：纸白圆点，左右滑动带一点 --ease-pop 的弹性 */
.pswitch::after {
  content: '';
  position: absolute;
  top: 50%;
  left: 3px;
  width: 0.95rem;
  height: 0.95rem;
  margin-top: -0.475rem;
  border-radius: 50%;
  background: var(--paper-lite);
  border: 1px solid color-mix(in srgb, var(--ink) 18%, transparent);
  box-shadow: var(--shadow-soft);
  transition: left var(--dur-gentle, 220ms) var(--ease-pop, ease);
}
.pswitch:checked {
  background: var(--matcha);
  border-color: transparent;
}
.pswitch:checked::after {
  left: calc(100% - 0.95rem - 3px);
}
.pswitch:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
.pswitch:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
@media (prefers-reduced-motion: reduce) {
  .pswitch,
  .pswitch::after {
    transition: none;
  }
}
</style>
