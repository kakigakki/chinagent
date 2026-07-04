"""run_level.py 的合规检查纯函数单测（不调 LLM）——评估器自身也要可信（M4 的教训）。

07-04 产品决策：对话只有中文，任何假名（平/片）全档位违规——翻译功能将来另做。
"""

from evals.run_level import check_advanced, check_beginner, check_intermediate


def test_beginner_pass():
    assert check_beginner("我喜欢中文歌。你呢？") == []


def test_beginner_catches_latin_words():
    assert any("拉丁字母" in p for p in check_beginner("我喜欢 City Pop。"))


def test_kana_flagged_in_all_bands():
    # 括号里也不行——对话不掺日语是全档位铁律（平假名/片假名都抓）。
    assert any("假名" in p for p in check_beginner("你喜欢咖啡吗？（コーヒーが好き？）"))
    assert any("假名" in p for p in check_intermediate("我周末喜欢听ロック，很放松，你也听吗？"))
    assert any(
        "假名" in p
        for p in check_advanced(
            "我最近很喜欢听那种适合晚上散步的歌，きっと你也会喜欢，回头发你歌单，一起听听看怎么样？"
        )
    )


def test_beginner_catches_long_sentences():
    long = "我最近特别喜欢在下班的路上听一些让人放松的歌曲因为工作很累。真的很不错呢我觉得。"
    assert any("句长" in p for p in check_beginner(long))


def test_beginner_catches_too_many_sentences():
    assert any("句数" in p for p in check_beginner("好。很好。非常好。太好了。真好。"))


def test_intermediate_pass():
    assert check_intermediate("我周末一般去公园散步，有时候也在家看电影。你周末喜欢做什么？") == []


def test_intermediate_catches_oversimplified():
    assert any("敷衍" in p for p in check_intermediate("我喜欢。你呢？"))


def test_intermediate_catches_overlong():
    blob = "我最近在听很多不同类型的歌曲" * 15
    assert any("160" in p for p in check_intermediate(blob))


def test_advanced_catches_oversimplified():
    assert any("简化" in p for p in check_advanced("我喜欢歌。"))


def test_advanced_normal_reply_not_flagged():
    ok = "我最近很喜欢听那种有点慵懒、适合晚上一个人走路的歌，旋律一起来整个人就放松了，你现在最常单曲循环的是哪首歌呢？"
    assert check_advanced(ok) == []


def test_intermediate_comma_chained_clauses_not_flagged():
    # 逗号串联的短小句是自然中文，不该被按句号口径冤枉成"长句"（07-04 校准）。
    ok = "喜欢呀，我几乎每天都要喝一杯，早上不喝总觉得没精神，哈哈。你呢，你喜欢美式还是拿铁？"
    assert check_intermediate(ok) == []
