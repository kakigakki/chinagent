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
// 上面三段行为（hidden 三点 / 🔊 / 拼音切换）逐字节保持。
//
// M4.6 翻译辅助：
// - 小梅正文渲染统一换成 TappableText（分词可点查义 + pinyinOn 时套 ruby 注音）——
//   放弃 markdown 路径：M2.9 后 prompt 已禁 markdown，小梅回复本就纯口语文本，无损。
// - 🔊 旁加「訳」折叠按钮：点开调 /translate 出日语整句翻译，显示在正文下方，可再点收起。
//   铁律：TappableText / 译文只在展示层，绝不写回 message 或对话 payload。
import { computed, ref } from 'vue'
import { translate } from '@/api/translateApi'
import BaseDots from '@/components/base/BaseDots.vue'
import TappableText from '@/components/TappableText.vue'
import { useAudio } from '@/composables/useAudio'
import { t } from '@/lib/i18n'
import type { ChatMessage } from '@/types'

const props = defineProps<{ message: ChatMessage }>()

const isUser = computed(() => props.message.role === 'user')

const { speaking, speak, stop } = useAudio()
// 这条消息正在被朗读吗（speak 内部 trim 过，比较时也 trim 保持一致）。
const isSpeaking = computed(() => speaking.value === props.message.content.trim())

// 🔊 再点一下 = 停止（简单的播放/停止切换）。
function toggleSpeak() {
  if (isSpeaking.value) stop()
  else speak(props.message.content)
}

// ── 「訳」整句翻译（默认收起，tap 才出现）─────────────────────────────
// 译文只缓存在本组件 ref，绝不写回 message/payload（铁律：翻译只长在 UI 层）。
const showTrans = ref(false)
const transText = ref<string | null>(null)
const transLoading = ref(false)
const transError = ref(false)

async function toggleTranslate() {
  // 已展开 → 收起（保留已取到的译文，下次展开不重复请求）。
  if (showTrans.value) {
    showTrans.value = false
    return
  }
  showTrans.value = true
  if (transText.value !== null) return // 已翻过（translateApi 也有缓存，双保险）
  transLoading.value = true
  transError.value = false
  try {
    transText.value = await translate(props.message.content)
  } catch {
    transError.value = true
  } finally {
    transLoading.value = false
  }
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
    <!-- AI：正文用 TappableText（分词可点查义 + pinyinOn 时套 ruby 注音）。
         小梅的台词用手写体（font-hand），与舞台字幕同一层视觉 -->
    <div
      v-else
      class="bubble bubble-chara font-hand max-w-[82%] rounded-[var(--radius-bubble)] rounded-bl-[6px] bg-[var(--paper)] px-[0.9rem] py-[0.55rem] leading-[1.65] text-[var(--ink)] shadow-[var(--shadow-soft)] [overflow-wrap:anywhere]"
    >
      <!-- 音声同步显示：藏着的消息只给"正在说话"三点动画，正文和 🔊 都不渲染 -->
      <BaseDots v-if="message.hidden" class="opacity-70" />
      <template v-else-if="message.content">
        <!-- 分词可点查义 + pinyinOn 时套 ruby 注音（内部已处理，替代旧 PinyinText/markdown 分支） -->
        <TappableText :text="message.content" />
        <!-- 「訳」整句翻译：默认收起，点开在正文下方显示日语译文（浅色小字块），可再点收起 -->
        <div v-if="showTrans" class="trans-box mt-1.5 rounded-[10px] px-2 py-1.5 text-[0.82rem] leading-relaxed">
          <span v-if="transLoading" class="opacity-60">{{ t('chat.translating') }}</span>
          <span v-else-if="transError" class="text-warn">{{ t('chat.translateFailed') }}</span>
          <span v-else>{{ transText }}</span>
        </div>
        <!-- 右下角工具：訳 折叠翻译 + 🔊 朗读 -->
        <div class="mt-1 flex items-center justify-end gap-1">
          <button
            class="icon-btn text-[0.8rem]"
            :class="{ 'icon-btn--on': showTrans }"
            :title="showTrans ? t('chat.translateClose') : t('chat.translateOpen')"
            @click="toggleTranslate"
          >
            訳
          </button>
          <button
            class="icon-btn"
            :title="isSpeaking ? t('chat.stopSpeak') : t('chat.speak')"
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

/* 「訳」展开态：点亮（区别于收起态的淡显）——派生底色留 CSS */
.icon-btn--on {
  opacity: 1;
  color: var(--matcha);
  background: color-mix(in srgb, var(--matcha) 12%, transparent);
}

/* 整句译文块：正文下方一条浅抹茶底的小字纸片（日语译文）——派生底色留 CSS（圆角/内距/字号原子化） */
.trans-box {
  background: color-mix(in srgb, var(--matcha) 7%, var(--paper));
  border: 1px solid color-mix(in srgb, var(--ink) 10%, transparent);
  color: var(--ink);
}
</style>
