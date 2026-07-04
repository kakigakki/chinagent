# 技术设计：sfx 文件播放层 + 合成兜底

## sfx.ts 结构改造

现有 5 个导出（pop/ding/paper/page/fanfare）都是合成实现。改造：
- 把每个合成实现改名为内部 `synthPop/synthDing/synthPaper/synthPage/synthFanfare`（逻辑照搬，不动音色）。
- 加文件层：
  ```
  // 构建期扫描 assets/sfx/*.{mp3,ogg,wav} → { name: url }
  const FILES = import.meta.glob('@/assets/sfx/*.{mp3,ogg,wav}', { eager:true, import:'default' })
  const fileUrl: Record<string,string> = {}  // name → url（basename 去扩展名）
  for (const [path,url] of Object.entries(FILES)) fileUrl[basename(path)] = url as string
  const bufCache: Record<string, AudioBuffer> = {}  // 解码缓存
  ```
- `playFile(name)`：sync 返回 boolean「是否接管」——
  - `const url = fileUrl[name]; if (!url) return false`
  - `const c = ensure(); if (!c || !master) return true`（有文件但 sfx 关/未解锁 → 静默、但仍算"文件接管"，不回退合成）
  - 若 `bufCache[name]` 有 → 立即 `playBuffer`；否则 `fetch(url).then(decodeAudioData)` 缓存后播（首次略延迟）。
  - `playBuffer`：`createBufferSource → connect(master) → start()`（走统一音量）。
  - return true。
- 每个公开函数变分发器：
  ```
  export function fanfare() { if (!playFile('fanfare')) synthFanfare() }
  export function ding()    { if (!playFile('ding'))    synthDing() }
  ...
  ```
- `ensure()` / master / sfxOn 逻辑不变（文件与合成共用同一 AudioContext + master gain + 开关）。

## 即插即用

- 无文件（现状）→ `fileUrl` 空 → 全部回退合成，零回归。
- 用户丢 `assets/sfx/fanfare.mp3` → glob 构建期发现 → `fanfare()` 走文件。删掉 → 回退合成。改代码：无。
- runtime fetch 的是**同源打包资产**（浏览器里，不受本地 Bash 沙箱影响），可正常解码。

## README（assets/sfx/README.md）

命名约定 + 支持格式（mp3/ogg/wav）+ 事件对应表（fanfare=通关 / ding=beat 通过 / paper=错题便签 /
page=场景开场 / pop=备用）+ 推荐 CC0 音源（Kenney Interface Sounds、Pixabay、Mixkit）+
示例获取命令（用户本机 `curl` / 浏览器下载后改名放入）。**授权限 CC0 / 可商用免归属**。

## 兼容 / 回滚

- 纯附加：无文件时行为 == 现状。Debug 试听照旧（试听当前生效版）。
- 回滚 = 还原 sfx.ts（删文件层）。

## 验证

- `npm run build` 过（无文件，glob 空，合成兜底）。
- （用户）放一个 fanfare.mp3 → 通关/试听变文件声；删掉 → 回合成。
