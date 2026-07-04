<script setup lang="ts">
// 拼音注音文本（M3.5）：把一段中文渲染成 <ruby>字<rt>拼音</rt></ruby>（像日语 furigana）。
// - token 从 POST /pinyin 拉（speechApi 里有模块级缓存，同文本只请求一次）；
// - 汉字可点：点一个字朗读该字（useAudio，走 /tts + 兜底）；
// - 加载中/请求失败：先显示纯文本——内容不闪断、不因注音失败丢消息。
import { ref, watch } from 'vue'
import { fetchPinyin } from '@/api/speechApi'
import { useAudio } from '@/composables/useAudio'
import { t } from '@/lib/i18n'
import type { PinyinToken } from '@/types'

const props = defineProps<{ text: string }>()

const tokens = ref<PinyinToken[] | null>(null) // null = 还没拿到（显示纯文本）
const { speak } = useAudio()

// text 变化就重新拉注音（immediate：首次挂载也拉）。
// 防抖 300ms：流式回复期间 content 每来一个 chunk 都会变——不防抖会对着 /pinyin 连环轰炸。
// 防抖后：流式中几乎不发请求（一直被重置），流式结束稳定 300ms 才拉一次定稿注音。
let debounceTimer: ReturnType<typeof setTimeout> | undefined
watch(
  () => props.text,
  (text) => {
    clearTimeout(debounceTimer)
    tokens.value = null
    if (!text) return
    debounceTimer = setTimeout(async () => {
      try {
        const result = await fetchPinyin(text)
        // 异步回来时 text 可能又变了（watch 已再次触发）——只接受还新鲜的结果。
        if (props.text === text) tokens.value = result
      } catch {
        // 拉不到注音就保持纯文本显示，不打扰用户。
      }
    }, 300)
  },
  { immediate: true },
)
</script>

<template>
  <!-- leading-loose：给 rt 注音留出行高，避免上下行的拼音和汉字打架 -->
  <span v-if="tokens" class="whitespace-pre-wrap leading-loose">
    <template v-for="(tok, i) in tokens" :key="i">
      <!-- 汉字：ruby 注音 + 可点朗读 -->
      <ruby
        v-if="tok.p"
        class="cursor-pointer rounded hover:bg-base-300/60"
        :title="t('chat.readToken', { w: tok.t })"
        @click="speak(tok.t)"
        >{{ tok.t }}<rt class="select-none text-[0.6em] opacity-70">{{ tok.p }}</rt></ruby
      >
      <!-- 非汉字（标点/空格/假名/换行…）：原样输出 -->
      <template v-else>{{ tok.t }}</template>
    </template>
  </span>
  <!-- 注音还没到（或失败）：纯文本兜底，保留换行 -->
  <span v-else class="whitespace-pre-wrap">{{ text }}</span>
</template>
