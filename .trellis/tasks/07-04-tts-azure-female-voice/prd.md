# TTS を Azure Neural 対応 + 小梅を女声に

## Goal

tts_provider 鈎子に azure 実装（REST+SSML、晓晓=若い女性声）を追加。OpenAI 側も既定音色を alloy→nova（女声）へ即時切替。Azure key はユーザー取得待ち＝コードと手順を先に用意。

## Requirements

- Azure Speech provider（REST+SSML，XML 转义，httpx 复用既有依赖）接入 tts_provider 钩子。
- 默认音色按 provider 分：openai=nova（女声）/ azure=zh-CN-XiaoxiaoNeural（晓晓，年轻女声）。
- Azure key 由用户自行开通（免费层 F0 每月 50 万字符）；未配置时明确报错→502→浏览器兜底。

## Acceptance Criteria

- [x] OpenAI 侧即刻生效：nova 女声真实合成并人耳确认（research/nova-voice.mp3）。
- [x] Azure 分支单测 2 个（分发+SSML 转义+晓晓默认音色 / 未配置→502）；共 82 passed，ruff 绿。
- [x] README 写明 Azure 开通与切换步骤（.env.example 受权限保护未改，说明放 README）。
- [ ] Azure 实际音质确认——**等用户配好 AZURE_SPEECH_KEY 后**切换试听（配置即换，零代码）。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
