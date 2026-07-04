# M3.1 beat 指针实测（便利店 d1）
## Prompt 体积对比（字符数，token 约为其 0.6~1 倍）

- 旧（全脚本笔记，beat_index=None）：2682
- 新（beat_index=0）：2520
- 新（beat_index=1）：2522
- 新（beat_index=2）：2527
- 新（beat_index=3）：2524
- 新（beat_index=4，收尾）：2200

## 对话过程（每轮：chat 用当前指针 → detect 判定 → 指针推进）

[开场 beat=0] 🧧 欢迎光临～需要看看什么吗？
[beat=0] 👤 你好！
  🧧 你好呀～要买水还是点心？
  ⚙️ beat_completed=True → 指针 0 → 1
[beat=1] 👤 请问这瓶乌龙茶多少钱？
  🧧 这瓶乌龙茶 6 块钱。这个买两瓶的话，第二瓶半价哦。
  ⚙️ beat_completed=True → 指针 1 → 2
[beat=2] 👤 那我要这瓶乌龙茶，还有两个饭团。
  🧧 好呀，一瓶乌龙茶，还有两个饭团。要不要我一起帮你结账？
  ⚙️ beat_completed=True → 指针 2 → 3
[beat=3] 👤 好的，我用手机扫码付。
  🧧 可以，扫码这边就行。总共是 18 块，谢谢你呀～
  ⚙️ beat_completed=True → 指针 3 → 4
[beat=4(收尾)] 👤 谢谢你，再见！
  🧧 不客气，欢迎下次再来呀～你这次说得很自然，买东西这段已经很顺了。
  ⚙️ beat_completed=None → 指针 4 → 4

最终指针：4（共 4 个节点，≥4 即进入收尾模式）
