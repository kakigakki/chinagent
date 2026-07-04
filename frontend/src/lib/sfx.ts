// 卡通拟音（M4.4，design §11 / Q14）：Web Audio 代码合成——零资产、零版权、参数可调。
// 三个音色对应三个仪式时刻（高频事件明确无声）：
//   pop()  = 便签贴上的「啵」   （触发点：ErrorCardList 便签入场、胶带压上的瞬间）
//   ding() = beat 通过的「叮～」 （触发点：useChat 里 beat_completed===true 推进指针处）
//   page() = 场景开场的「唰」   （触发点：useChat 的 startScript）
//
// AudioContext 是模块级惰性单例：第一次要出声才 new（多半在用户手势里——startScript 是
// 点击触发的）。浏览器 autoplay 策略下 ctx 可能是 suspended：尝试 resume，
// 还不是 running 就**静默跳过**这一声——绝不报错、绝不打断界面（design 铁律）。
// 总音量走一个 master GainNode（0.25）：想整体调响/调轻只动这一个数。
import { sfxOn } from '@/lib/prefs'

let ctx: AudioContext | null = null
let master: GainNode | null = null

// 拿到「可以出声」的 AudioContext，拿不到（开关关着 / autoplay 拦截 / 环境不支持）返回 null。
// 每个音色函数开头调它——sfxOn 的检查集中在这里，三个触发点不必各自操心。
function ensure(): AudioContext | null {
  if (!sfxOn.value) return null
  try {
    if (!ctx) {
      ctx = new AudioContext()
      master = ctx.createGain()
      master.gain.value = 0.25 // 总音量：卡通拟音是佐料不是主菜，压低存在感
      master.connect(ctx.destination)
    }
    // suspended（页面还没有过用户手势）→ 尝试唤醒；这次多半赶不上，下次就 running 了。
    if (ctx.state === 'suspended') void ctx.resume().catch(() => {})
    return ctx.state === 'running' ? ctx : null
  } catch {
    return null // 老浏览器没有 AudioContext 等：整个音效系统静默退场
  }
}

/** 便签「啵」：正弦 300→150Hz 滑落 + 180ms 指数衰减（吸盘贴上的弹性，拉长给足回响）。 */
export function pop() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  const osc = c.createOscillator()
  osc.type = 'sine'
  osc.frequency.setValueAtTime(300, t)
  osc.frequency.exponentialRampToValueAtTime(150, t + 0.18)
  const gain = c.createGain()
  gain.gain.setValueAtTime(0.8, t)
  gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.18)
  osc.connect(gain).connect(master)
  osc.start(t)
  osc.stop(t + 0.2)
}

/** beat 通过「叮～」：三角波 880Hz 基音 + 1320Hz 泛音，800ms 指数衰减（小铃铛余音拉长）。 */
export function ding() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  // [频率, 相对音量]：泛音轻很多，只负责"金属感"
  for (const [freq, vol] of [
    [880, 0.5],
    [1320, 0.18],
  ] as const) {
    const osc = c.createOscillator()
    osc.type = 'triangle'
    osc.frequency.value = freq
    const gain = c.createGain()
    gain.gain.setValueAtTime(vol, t)
    gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.8)
    osc.connect(gain).connect(master)
    osc.start(t)
    osc.stop(t + 0.82)
  }
}

/** 便签贴上「唰沙沙」：三粒短白噪声错峰叠出，中心频率推高（脆的纸嘶）+ 高通去掉低频闷音，
 *  纸张摩擦感更强烈。比 page 的「翻页唰」更碎更贴纸，专给错题便签落定这一下。 */
export function paper() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  // [起始偏移, 带通中心Hz, 音量, 时长]：三粒错峰叠出「唰-沙-沙」的碎纸摩擦；中心频率偏高更脆。
  for (const [offset, center, vol, dur] of [
    [0, 2000, 0.6, 0.14],
    [0.05, 2600, 0.48, 0.12],
    [0.1, 1500, 0.4, 0.16],
  ] as const) {
    const start = t + offset
    const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * dur), c.sampleRate)
    const data = buffer.getChannelData(0)
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
    const src = c.createBufferSource()
    src.buffer = buffer
    // 带通取脆的纸嘶频段 + 串一个高通把低频闷音砍掉（纸声主要在高频，去低频更"纸"不"噗"）。
    const bp = c.createBiquadFilter()
    bp.type = 'bandpass'
    bp.Q.value = 0.7 // 低 Q：带宽宽，宽频纸沙而非窄哨音
    bp.frequency.value = center
    const hp = c.createBiquadFilter()
    hp.type = 'highpass'
    hp.frequency.value = 1000 // 砍掉 1kHz 以下的闷音，留脆的高频摩擦
    const gain = c.createGain()
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.exponentialRampToValueAtTime(vol, start + 0.004) // 4ms 快起
    gain.gain.exponentialRampToValueAtTime(0.0001, start + dur)
    src.connect(bp).connect(hp).connect(gain).connect(master!)
    src.start(start)
    src.stop(start + dur + 0.02)
  }
}

/** 通关「登登登登～」：上行大三琶音 do-mi-sol-do-mi↑（C5→E6，5 音），错峰 120ms snappy 点亮，
 *  顶音上扬留长 + 叠两层泛音提亮，收出更欢快的「胜利感」。比 ding 更隆重，专给脚本通关这一下。 */
export function fanfare() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  // C5 / E5 / G5 / C6 / E6 的上行琶音（Hz）；多加个顶音 E6 上扬，末音留长。
  const notes = [523.25, 659.25, 783.99, 1046.5, 1318.51]
  notes.forEach((freq, i) => {
    const start = t + i * 0.12 // 错峰 120ms 依次点亮（比之前 snappy，更雀跃）
    const last = i === notes.length - 1
    const dur = last ? 1.0 : 0.24 // 顶音留长收尾（给足胜利余音）
    // 基音（triangle，柔和）+ 高八度 + 更高泛音（轻，提亮增添欢快的明亮感）。
    for (const [mult, vol] of [
      [1, 0.5],
      [2, 0.16],
      [3, 0.08],
    ] as const) {
      const osc = c.createOscillator()
      osc.type = 'triangle'
      osc.frequency.value = freq * mult
      const gain = c.createGain()
      gain.gain.setValueAtTime(vol, start)
      gain.gain.exponentialRampToValueAtTime(0.0001, start + dur)
      osc.connect(gain).connect(master!)
      osc.start(start)
      osc.stop(start + dur + 0.02)
    }
  })
}

/** 场景开场「呼——」：白噪声过带通，300ms 内中心频率 300→900Hz 上扫，再串低通砍掉高频，
 *  收出一声更闷的翻页/掀页声（低频为主，不刺耳）。 */
export function page() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  const dur = 0.3
  // 手工填一段白噪声 buffer（300ms 依旧很短，实时生成开销可忽略）
  const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * dur), c.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  const src = c.createBufferSource()
  src.buffer = buffer
  const bp = c.createBiquadFilter()
  bp.type = 'bandpass'
  bp.Q.value = 1.2
  bp.frequency.setValueAtTime(300, t) // 起点更低
  bp.frequency.exponentialRampToValueAtTime(900, t + dur) // 上限从 2200 压到 900，去掉刺耳高频
  // 再串一个低通把 1.2kHz 以上的高频砍掉，整体更闷（沉在低频）。
  const lp = c.createBiquadFilter()
  lp.type = 'lowpass'
  lp.frequency.value = 1200
  // 包络：2ms 快起 → 结尾衰完，避免噪声的咔哒边缘
  const gain = c.createGain()
  gain.gain.setValueAtTime(0.0001, t)
  gain.gain.exponentialRampToValueAtTime(0.7, t + 0.02)
  gain.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  src.connect(bp).connect(lp).connect(gain).connect(master)
  src.start(t)
  src.stop(t + dur)
}
