// 音效（M4.4 起）：两条路——**现成音频文件优先，合成音兜底**。
//   放了 src/assets/sfx/<name>.{mp3,ogg,wav}（name ∈ fanfare/ding/paper/page/pop）→ 播文件；
//   没放 → 回退下面的 Web Audio 合成实现（零资产、参数可调）。用户丢文件即生效、删掉即回退，零改代码。
// 事件对应：
//   fanfare() = 脚本通关（触发点：useChat onScriptCleared）
//   ding()    = beat 通过（触发点：useChat beat_completed===true 推进指针处）
//   paper()   = 错题便签贴上（触发点：ErrorCardList 便签入场、胶带压上的瞬间）
//   page()    = 场景开场（触发点：useChat 的 startScript）
//   pop()     = 备用（旧便签音，业务暂未使用）
//
// AudioContext 是模块级惰性单例：第一次要出声才 new（多半在用户手势里）。autoplay 策略下
// ctx 可能 suspended：尝试 resume，还不是 running 就**静默跳过**这一声——绝不报错、不打断界面。
// 文件与合成共用同一 AudioContext + master GainNode（0.25）+ sfxOn 开关：音量/静音一处统管。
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

// ── 文件播放层：assets/sfx/<name>.{mp3,ogg,wav} 存在就播文件，否则回退合成 ──────────
// 构建期扫描：把放进 assets/sfx/ 的音频按「去扩展名的文件名」映射成 URL。空 = 没放任何文件（现状）。
const _sfxFiles = import.meta.glob('@/assets/sfx/*.{mp3,ogg,wav}', {
  eager: true,
  import: 'default',
}) as Record<string, string>
const _fileUrl: Record<string, string> = {}
for (const [path, url] of Object.entries(_sfxFiles)) {
  const base = path.split('/').pop()?.replace(/\.(mp3|ogg|wav)$/, '') ?? ''
  if (base) _fileUrl[base] = url
}
// 解码缓存：首次触发某音效才 fetch + decodeAudioData，之后即时复用。
const _bufCache: Record<string, AudioBuffer> = {}

// 播一个已解码的 buffer（经 master gain，跟合成音同一音量/静音）。
function _playBuffer(buf: AudioBuffer) {
  const c = ensure()
  if (!c || !master) return
  const src = c.createBufferSource()
  src.buffer = buf
  src.connect(master)
  src.start()
}

// 尝试用文件播放 name 对应的音效。返回是否「接管」：
//   有文件（不管这次是否真出声）→ true（调用方不要再回退合成）；无文件 → false（回退合成）。
function playFile(name: string): boolean {
  const url = _fileUrl[name]
  if (!url) return false // 没放这个文件 → 让调用方回退合成
  const c = ensure()
  if (!c) return true // sfx 关 / autoplay 未解锁：静默跳过，但仍算"文件版接管"（不回退合成）
  const cached = _bufCache[name]
  if (cached) {
    _playBuffer(cached)
  } else {
    // 首次：拉同源打包资产 → 解码 → 缓存 → 播（略有首帧延迟，之后即时）。失败静默。
    fetch(url)
      .then((r) => r.arrayBuffer())
      .then((ab) => c.decodeAudioData(ab))
      .then((buf) => {
        _bufCache[name] = buf
        _playBuffer(buf)
      })
      .catch(() => {})
  }
  return true
}

/** 便签「啵」：正弦 300→150Hz 滑落 + 180ms 指数衰减（吸盘贴上的弹性，拉长给足回响）。 */
function synthPop() {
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
function synthDing() {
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
function synthPaper() {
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
function synthFanfare() {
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
function synthPage() {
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

/** 盖章「啪」（复习答对）：一记短促的低频「咚」+ 一层噪声「拍」，像印章砸到纸上。 */
function synthStamp() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  // 低频「咚」：正弦 180→90Hz 极快下滑，60ms 收——印章落纸的实心撞击。
  const osc = c.createOscillator()
  osc.type = 'sine'
  osc.frequency.setValueAtTime(180, t)
  osc.frequency.exponentialRampToValueAtTime(90, t + 0.06)
  const g1 = c.createGain()
  g1.gain.setValueAtTime(0.9, t)
  g1.gain.exponentialRampToValueAtTime(0.0001, t + 0.08)
  osc.connect(g1).connect(master)
  osc.start(t)
  osc.stop(t + 0.1)
  // 一层极短噪声「拍」：过低通，给撞击加点"纸屑"质感。
  const dur = 0.04
  const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * dur), c.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  const noise = c.createBufferSource()
  noise.buffer = buffer
  const lp = c.createBiquadFilter()
  lp.type = 'lowpass'
  lp.frequency.value = 1800
  const g2 = c.createGain()
  g2.gain.setValueAtTime(0.5, t)
  g2.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  noise.connect(lp).connect(g2).connect(master)
  noise.start(t)
  noise.stop(t + dur + 0.02)
}

/** 换卡「刷」（复习/测评切下一张）：一段极短白噪声过带通高扫，比 page 更短更脆——纸片滑开的一下。 */
function synthCard() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  const dur = 0.09
  const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * dur), c.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  const src = c.createBufferSource()
  src.buffer = buffer
  const bp = c.createBiquadFilter()
  bp.type = 'bandpass'
  bp.Q.value = 0.9
  bp.frequency.setValueAtTime(1400, t) // 起点比 page 高
  bp.frequency.exponentialRampToValueAtTime(3200, t + dur) // 快速上扫，脆
  const gain = c.createGain()
  gain.gain.setValueAtTime(0.0001, t)
  gain.gain.exponentialRampToValueAtTime(0.55, t + 0.008)
  gain.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  src.connect(bp).connect(gain).connect(master)
  src.start(t)
  src.stop(t + dur + 0.02)
}

/** 测评定档「叮咚～」：一记温暖的大三度和弦铃(E5+G#5 同响)+ 高八度微光泛音,较长柔和衰减。
 *  和 fanfare(急促上行琶音、给"通关")区别开——这个是"评定揭晓"的温柔一下。 */
function synthChime() {
  const c = ensure()
  if (!c || !master) return
  const t = c.currentTime
  // 和弦：E5 + G#5(大三度) 同时响,柔和;再叠一层高八度 E6 很轻的"微光"。
  for (const [freq, vol, dur] of [
    [659.25, 0.42, 1.1], // E5
    [830.61, 0.36, 1.1], // G#5（大三度，明亮温暖）
    [1318.51, 0.1, 0.9], // E6 微光泛音
  ] as const) {
    const osc = c.createOscillator()
    osc.type = 'sine'
    osc.frequency.value = freq
    const gain = c.createGain()
    gain.gain.setValueAtTime(0.0001, t)
    gain.gain.exponentialRampToValueAtTime(vol, t + 0.02) // 柔起（非敲击）
    gain.gain.exponentialRampToValueAtTime(0.0001, t + dur) // 长而柔的余韵
    osc.connect(gain).connect(master)
    osc.start(t)
    osc.stop(t + dur + 0.02)
  }
}

// ── 公开分发器：文件优先、合成兜底 ────────────────────────────────────
// 放了 assets/sfx/<name>.{mp3,ogg,wav} → 播文件；没放 → 回退上面的合成实现。
// 调用方（ErrorCardList / useChat / DebugMenu）只认这 5 个名字，无需关心走文件还是合成。
export function pop() {
  if (!playFile('pop')) synthPop()
}
export function ding() {
  if (!playFile('ding')) synthDing()
}
export function paper() {
  if (!playFile('paper')) synthPaper()
}
export function fanfare() {
  if (!playFile('fanfare')) synthFanfare()
}
export function page() {
  if (!playFile('page')) synthPage()
}
export function stamp() {
  if (!playFile('stamp')) synthStamp()
}
export function card() {
  if (!playFile('card')) synthCard()
}
export function chime() {
  if (!playFile('chime')) synthChime()
}
