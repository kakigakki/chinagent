"""run_level.py 的合规检查纯函数单测（不调 LLM）——评估器自身也要可信（M4 的教训）。"""

from evals.run_level import check_advanced, check_beginner


def test_beginner_pass():
    assert check_beginner("我喜欢中文歌。你呢？") == []


def test_beginner_catches_latin_words():
    problems = check_beginner("我喜欢 City Pop。")
    assert any("拉丁字母" in p for p in problems)


def test_beginner_catches_katakana():
    assert any("片假名" in p for p in check_beginner("我喜欢听ロック。"))


def test_beginner_catches_long_sentences():
    long = "我最近特别喜欢在下班的路上听一些让人放松的歌曲因为工作很累。真的很不错呢我觉得。"
    assert any("句长" in p for p in check_beginner(long))


def test_beginner_catches_too_many_sentences():
    assert any("句数" in p for p in check_beginner("好。很好。非常好。太好了。真好。"))


def test_advanced_catches_oversimplified():
    assert check_advanced("我喜欢歌。") != []


def test_advanced_normal_reply_not_flagged():
    # 53 字 > 阈值 40：正常的高级档回复不该被误报成"刻意简化"。
    ok = "我最近很喜欢听那种有点慵懒、适合晚上一个人走路的歌，旋律一起来整个人就放松了，你现在最常单曲循环的是哪首歌呢？"
    assert check_advanced(ok) == []
