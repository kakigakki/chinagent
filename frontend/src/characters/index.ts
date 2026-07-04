// 角色配置（M4.4，Q7 多角色插座）：角色 = 一个配置对象（名字/点缀色/立绘集）。
// V1 只有小梅；未来加角色 = 在 CHARACTERS 里加一项 + 把立绘放进约定目录，别处零改动。
// 错误记忆按用户**全局共享**（档案袋世界观）——换角色只换外观和点缀色，不切数据。
// 音色/人设卡的每角色化不在本期（后端零改动铁律），V1 音色沿用全局配置。
import { ref } from 'vue'

// 角色的四种舞台状态（差分）。V1 舞台只用到 idle/thinking/speaking；
// happy 缺"开心"触发信号，先留着插座（设计定案，见 design.md §4）。
export type CharaState = 'idle' | 'happy' | 'thinking' | 'speaking'

export interface Character {
  id: string
  name: string
  tagline: string
  /** CSS 颜色，写入 --chara-accent（名牌/音符等点缀跟着换） */
  accent: string
  /** 各状态立绘 URL；'' = 该差分缺图（用 idle 兜底） */
  images: Record<CharaState, string>
  /** true = 连 idle 立绘都没有，渲染内置 SVG 占位角色（PlaceholderChara） */
  placeholder?: boolean
}

// 立绘约定路径：src/assets/characters/<id>/{idle|happy|thinking|speaking}.png（透明底）。
// import.meta.glob 在构建期扫描目录：把 PNG 放进去就即插即用，一行代码不用改。
const charaFiles = import.meta.glob('@/assets/characters/*/*.png', {
  eager: true,
  import: 'default',
}) as Record<string, string>

function loadImages(id: string): Record<CharaState, string> {
  const find = (state: CharaState) =>
    Object.entries(charaFiles).find(([path]) => path.includes(`/characters/${id}/${state}.png`))?.[1] ?? ''
  return {
    idle: find('idle'),
    happy: find('happy'),
    thinking: find('thinking'),
    speaking: find('speaking'),
  }
}

// idle 是底线：有 idle 就能上台（缺的差分拿 idle 顶）；连 idle 都没有才走 SVG 占位。
function defineCharacter(base: Omit<Character, 'images' | 'placeholder'>): Character {
  const images = loadImages(base.id)
  return { ...base, images, placeholder: !images.idle }
}

export const CHARACTERS: Character[] = [
  defineCharacter({ id: 'xiaomei', name: '小梅', tagline: '一起学中文的小伙伴', accent: '#C96F4A' }),
]

// 当前登台的老师。V1 固定小梅；将来「更换老师」= 改这个 ref。
export const activeCharacter = ref(CHARACTERS[0])
