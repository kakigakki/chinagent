"""终端版聊天，用来在不写前端的情况下直接验证 AI 核心。

运行（在 backend/ 目录下，且已激活虚拟环境）：
    python cli.py

📘 本文件涉及的难语法：① 导入 / ⑫ __main__ / ⑬ try-except / ⑭ print(end,flush) /
   ④ 生成器遍历 —— 详见 PYTHON_NOTES.md
"""

# 注意这里是 from app.llm（不是 .llm）：因为 cli.py 在 backend/ 根目录直接运行，
# 此时「app」是一个可导入的包（app/ 下有 __init__.py）。📘[手册:①]
from app.llm import stream_reply


def main():
    print("=== 小梅 · 中文学习伙伴（输入 quit 退出）===")
    # 显式声明类型：history 是「字典的列表」，存放整段对话历史。📘[手册:②]
    history: list[dict] = []

    while True:  # 无限循环，靠下面的 break 退出
        # try/except：input() 在用户按 Ctrl-D / Ctrl-C 时会抛异常，这里优雅处理。📘[手册:⑬]
        try:
            user = input("\n你: ").strip()  # .strip() 去掉首尾空白
        except (EOFError, KeyboardInterrupt):  # 一次捕获两种中断异常
            print("\n再见！")
            break  # 跳出 while 循环

        if user in ("quit", "exit", "q"):  # x in (...) 判断是否是其中之一
            print("再见！")
            break
        if not user:        # 空输入（not 空串 = True）就跳过本轮
            continue        # 回到 while 顶部

        # 把用户这句加进历史（字典 = JS 的对象字面量）
        history.append({"role": "user", "content": user})

        # end="" 让「小梅: 」后面不换行，flush=True 立刻显示，配合下面逐字打印。📘[手册:⑭]
        print("小梅: ", end="", flush=True)
        reply = ""
        for text in stream_reply(history):  # 遍历生成器：拿一段、打一段（打字机效果）📘[手册:④]
            print(text, end="", flush=True)
            reply += text   # 同时把完整回复攒起来
        print()             # 这一行单独 print() 只为输出一个换行

        # 把小梅的完整回复也加进历史，下一轮模型才有上下文
        history.append({"role": "assistant", "content": reply})


# 只有「直接运行 python cli.py」时才执行 main()；被 import 时不自动跑。📘[手册:⑫]
if __name__ == "__main__":
    main()
