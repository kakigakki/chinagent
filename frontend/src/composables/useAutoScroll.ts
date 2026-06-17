// 自动滚动到底部：当 source 变化时，把容器元素滚到最底。
// 用于聊天消息流式增长时让视图自动跟随。
import { nextTick, watch, type Ref } from 'vue'

export function useAutoScroll(el: Ref<HTMLElement | null>, source: () => unknown) {
  watch(source, async () => {
    await nextTick() // 等 DOM 更新完（新内容渲染出来）再滚，否则 scrollHeight 还是旧的
    el.value?.scrollTo({ top: el.value.scrollHeight })
  })
}
