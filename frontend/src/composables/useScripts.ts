// 脚本列表状态 composable：拉取并缓存内置脚本库，给「场景选择」面板用。
// 传输细节下沉到 @/api/scriptApi，这里只管 loading/error/缓存。

import { ref } from 'vue'
import { fetchScripts } from '@/api/scriptApi'
import type { Script } from '@/types'

export function useScripts() {
  const scripts = ref<Script[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function load() {
    if (scripts.value.length || loading.value) return // 已加载或正在加载就不重复拉
    loading.value = true
    error.value = null
    try {
      scripts.value = await fetchScripts()
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
    } finally {
      loading.value = false
    }
  }

  return { scripts, loading, error, load }
}
