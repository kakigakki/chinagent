<script setup lang="ts">
// 基础按钮：薄封装 daisyUI 的 .btn，统一 variant / size / loading。
// 无业务逻辑——点击事件靠原生 click 透传给父组件（根元素就是 <button>）。
withDefaults(
  defineProps<{
    variant?: 'primary' | 'outline' | 'ghost' | 'neutral'
    size?: 'xs' | 'sm' | 'md'
    loading?: boolean
    disabled?: boolean
  }>(),
  { variant: 'neutral', size: 'md', loading: false, disabled: false },
)

const VARIANT_CLASS = {
  primary: 'btn-primary',
  outline: 'btn-outline',
  ghost: 'btn-ghost',
  neutral: '',
} as const

const SIZE_CLASS = { xs: 'btn-xs', sm: 'btn-sm', md: '' } as const
</script>

<template>
  <button class="btn" :class="[VARIANT_CLASS[variant], SIZE_CLASS[size]]" :disabled="disabled || loading">
    <span v-if="loading" class="loading loading-dots loading-sm" />
    <slot v-else />
  </button>
</template>

<style scoped>
/* M4.4 Step 3：实心/描边按钮给一层软影（绘本的"贴纸感"）；ghost 保持无影。
   颜色/圆角/手写字体已由 kissaten 主题 + style.css 全局路由到 tokens，这里不重复。 */
.btn:not(.btn-ghost):not(:disabled) {
  box-shadow: var(--shadow-soft);
}
</style>
