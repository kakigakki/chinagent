# 音效文件（现成音频，可选）

把音频文件按下面的**约定文件名**放进这个目录，App 构建时会自动发现并**优先播文件**；
没放的就**回退到 `src/lib/sfx.ts` 里的合成音**。丢文件即生效、删文件即回退，**不用改代码**。

## 命名约定

`src/assets/sfx/<name>.<ext>`，`ext ∈ mp3 | ogg | wav`，`<name>` 必须是下面五个之一：

| 文件名 | 触发时机 | 建议音色 |
|---|---|---|
| `fanfare` | 脚本**通关**庆祝 | 上扬的胜利小号 / 欢快 jingle（~1s） |
| `ding` | 一个 **beat 通过** | 清脆小铃「叮」 |
| `paper` | **错题便签**贴上 | 纸张摩擦 / 便签轻拍「沙」 |
| `page` | **场景开场** | 翻页 / 掀页「唰」（偏闷） |
| `pop` | 备用（当前业务未用） | — |

例：放 `fanfare.mp3` → 通关就播它；删掉 → 回退合成的上行琶音。

## 授权（重要）

**只用 CC0 / 公有领域 / 可商用免归属**的音效——本项目会上线，别用需要署名或非商用的素材。

## 从哪拿（CC0 / 免费商用来源）

- **Kenney** — <https://kenney.nl/assets?q=audio>（Interface Sounds / Casino Audio 等，**CC0**，最省心）
- **Pixabay Sound Effects** — <https://pixabay.com/sound-effects/>（Pixabay License，可商用免归属）
- **Mixkit SFX** — <https://mixkit.co/free-sound-effects/>（Mixkit Free License，可商用免归属）

挑好后下载、改成上面的约定名、放进本目录即可。

## 快捷获取（在你本机跑；本仓库沙箱无法联网下载）

浏览器下载后改名放入最简单。也可以命令行拉（示例，URL 换成你选中的 CC0 文件直链）：

```bash
cd frontend/src/assets/sfx
curl -L -o fanfare.mp3 "<你选的 CC0 直链>"
curl -L -o ding.mp3    "<你选的 CC0 直链>"
curl -L -o paper.mp3   "<你选的 CC0 直链>"
curl -L -o page.mp3    "<你选的 CC0 直链>"
```

放好后：`?debug=1` 打开左下 ⚙ Debug 菜单 → 🎺/🔔/📃/📄 逐个试听（试听的就是当前生效版）。
