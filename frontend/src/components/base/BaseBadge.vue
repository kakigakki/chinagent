<script setup lang="ts">
// 基础徽章：薄封装 daisyUI 的 .badge。
withDefaults(defineProps<{ variant?: 'primary' | 'ghost'; size?: 'sm' | 'md' }>(), {
  variant: 'ghost',
  size: 'sm',
})

const VARIANT_CLASS = { primary: 'badge-primary', ghost: 'badge-ghost' } as const
const SIZE_CLASS = { sm: 'badge-sm', md: '' } as const
</script>

<template>
  <span class="badge" :class="[VARIANT_CLASS[variant], SIZE_CLASS[size]]"><slot /></span>
</template>
