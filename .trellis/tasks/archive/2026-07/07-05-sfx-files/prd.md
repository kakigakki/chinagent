# PRD：sfx 现成音效——文件播放系统 + 合成兜底

## 背景

合成音效（Web Audio 现算）用户不满意，想用现成音频。做一个**文件播放层**：放了音频文件就
用文件、没放就回退现有合成音。因本沙箱**无法联网下载**，CC0 默认音由用户自取（给命令/来源），
系统做好即插即用 + 兜底，用户丢文件即生效。

## 需求 / 验收标准

1. `sfx.ts` 加文件播放层：约定 `src/assets/sfx/<name>.{mp3|ogg|wav}`，`name ∈ {fanfare, ding, paper, page, pop}`。
2. 触发某音效时：**该 name 有文件 → 播文件**（经现有 AudioContext + master 音量 + `sfxOn` 开关 +
   autoplay 兜底静默）；**无文件 → 回退现有合成实现**（行为与现在一致）。
3. 文件解码（decodeAudioData）**缓存**，首次触发解码、后续即时；播放走 master GainNode（统一音量/静音）。
4. 现状（无任何文件）= 全部回退合成音，功能与今天完全一致（零回归）。
5. 用户把文件按约定名丢进 `assets/sfx/` → 构建期 `import.meta.glob` 自动发现 → 该音效即切成文件版；
   删掉文件 → 自动回退合成。**无需改代码**。
6. `assets/sfx/README.md`：写清命名约定、支持格式、推荐 **CC0/免版权** 音源（Kenney / Pixabay / Mixkit）
   + 可直接跑的获取命令示例（供用户在本机 `!curl` 或浏览器下载）。**授权限 CC0/可商用免归属**。
7. Debug 菜单音效试听（fanfare/ding/paper/page）沿用——试听的是"当前生效版"（有文件播文件、否则合成）。

## 边界 / 非目标

- 纯前端。不引入音频库（用原生 Web Audio decodeAudioData）。
- 不在仓库预置音频文件（沙箱下不了；也避免体积/授权风险，交给用户放）。
- `sfxOn` 关 / autoplay 未解锁时：文件版同样静默跳过（与合成音一致）。
- 不做每音效音量微调 UI（本期统一走 master；需要再说）。
