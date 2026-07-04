<script setup lang="ts">
// 单条消息气泡。user 靠右(primary)、assistant 靠左。内容为空时显示「…」占位。
// AI(assistant) 回复用 markdown 渲染；用户消息保持纯文本（避免把用户输入当 HTML/markdown 解析）。
//
// M3.5：
// - 拼音开关开启时，AI 正文换 PinyinText（<ruby> 注音）——此时**放弃 markdown 渲染**，
//   注音只能按纯文本逐字对齐。可接受：M2.9 后 prompt 已禁掉加粗/列表，小梅的回复
//   基本是纯口语文本，实际损失≈0（万一带了 markdown 标记，也只是原样显示）。
// - AI 气泡右下角🔊朗读按钮：走 /tts，失败兜底浏览器 speechSynthesis（useAudio 内部处理）。
//
// 07-04 音声同步显示：message.hidden 时（自动朗读开着、音频还没响）不渲染正文和 🔊，
// 只显示"正在说话"打字指示器（BaseDots 三颗墨点）——文字与声音同时登场。
//
// M4.4 Step 3：气泡手写重做，脱离旧的对话气泡预制类——
// 小梅=纸白底+手绘描边+手写体（绘本对白），用户=抹茶底白字。
// 上面三段行为（hidden 三点 / 🔊 / 拼音切换 / markdown 路径）逐字节保持。
import { computed } from 'vue'
import BaseDots from '@/components/base/BaseDots.vue'
import PinyinText from '@/components/PinyinText.vue'
import { useAudio } from '@/composables/useAudio'
import { renderMarkdown } from '@/lib/markdown'
import { pinyinOn } from '@/lib/prefs'
import type { ChatMessage } from '@/types'

const props = defineProps<{ message: ChatMessage }>()

const isUser = computed(() => props.message.role === 'user')
const html = computed(() => renderMarkdown(props.message.content))

const { speaking, speak, stop } = useAudio()
// 这条消息正在被朗读吗（speak 内部 trim 过，比较时也 trim 保持一致）。
const isSpeaking = computed(() => speaking.value === props.message.content.trim())

// 🔊 再点一下 = 停止（简单的播放/停止切换）。
function toggleSpeak() {
  if (isSpeaking.value) stop()
  else speak(props.message.content)
}
</script>

<template>
  <div class="my-2 flex" :class="isUser ? 'justify-end' : 'justify-start'">
    <!-- 用户：纯文本，保留换行 -->
    <div
      v-if="isUser"
      class="bubble bubble-user max-w-[82%] whitespace-pre-wrap rounded-[var(--radius-bubble)] rounded-br-[6px] bg-[var(--matcha)] px-[0.9rem] py-[0.55rem] leading-[1.65] text-[var(--color-primary-content,#fffdf8)] shadow-[var(--shadow-soft)] [overflow-wrap:anywhere]"
    >
      {{ message.content }}
    </div>
    <!-- AI：markdown 渲染后的 HTML（markdown-it 已转义原始 HTML，安全）；拼音模式下换注音。
         小梅的台词用手写体（font-hand），与舞台字幕同一层视觉 -->
    <div
      v-else
      class="bubble bubble-chara font-hand max-w-[82%] rounded-[var(--radius-bubble)] rounded-bl-[6px] bg-[var(--paper)] px-[0.9rem] py-[0.55rem] leading-[1.65] text-[var(--ink)] shadow-[var(--shadow-soft)] [overflow-wrap:anywhere]"
    >
      <!-- 音声同步显示：藏着的消息只给"正在说话"三点动画，正文和 🔊 都不渲染 -->
      <BaseDots v-if="message.hidden" class="opacity-70" />
      <template v-else-if="message.content">
        <PinyinText v-if="pinyinOn" :text="message.content" />
        <div v-else class="markdown-body" v-html="html" />
        <!-- 朗读按钮：气泡内右下角一枚小图标，播放中变 ⏹ -->
        <div class="mt-1 text-right">
          <button
            class="icon-btn"
            :title="isSpeaking ? '停止朗读' : '朗读这条回复'"
            @click="toggleSpeak"
          >
            {{ isSpeaking ? '⏹' : '🔊' }}
          </button>
        </div>
      </template>
      <span v-else>…</span>
    </div>
  </div>
</template>

<style scoped>
/* 气泡公共形/底色/尾巴圆角已原子化到模板 class；
   小梅气泡的手绘描边（--border-sketch 整条 shorthand，无干净原子等价）留此。 */
.bubble-chara {
  border: var(--border-sketch);
}
</style>
