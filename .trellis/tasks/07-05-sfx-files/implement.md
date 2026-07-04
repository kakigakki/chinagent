# 执行计划：sfx 文件播放层

1. `lib/sfx.ts`：
   - 5 个合成实现改名为 `synthPop/synthDing/synthPaper/synthPage/synthFanfare`（逻辑照搬）。
   - 加 `import.meta.glob` 扫 `@/assets/sfx/*.{mp3,ogg,wav}` → `fileUrl[name]=url`（basename 去扩展名）。
   - `bufCache` + `playBuffer(buf)`（经 master）+ `playFile(name): boolean`（有文件→接管[解码缓存+播]，无→false）。
   - 公开 `pop/ding/paper/page/fanfare` 改为分发器：`if (!playFile(name)) synthX()`。
   - ensure()/master/sfxOn 不动。
2. `src/assets/sfx/README.md`（新）：命名约定 + 格式 + 事件表 + CC0 音源 + 获取命令示例。
   （建目录：放 README 即建。不预置音频。）
3. `npm run build` 过（glob 空 → 全回退合成，零回归）。
4. 给用户：获取 CC0 音效的具体命令/来源（本机自取），放入即生效。

## 验证
- build 通过；rg 确认公开导出仍是 pop/ding/paper/page/fanfare（DebugMenu/ErrorCardList/useChat 调用不变）。
- 逻辑复核：无文件时 playFile 返回 false → 走 synth（== 现状）。
