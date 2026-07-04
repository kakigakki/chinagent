"""M3.1 beat 状态机的测试：脚本引擎三形态 + detect 节点判定 + 路由接线 + HSK 注入。

两条**兼容红线**（M3.1 的回滚保险，必须用测试锁死）：
1. build_script_system_prompt(script, beat_index=None) 的输出和 M1 时代**逐字一致**
   ——用一份写死在本文件里的「黄金串」全文对比（改一个字都会红）。
2. build_detect_prompt(checklist, beat=None) 和现状**逐字一致**
   ——evals 黄金集走的就是这条零场景路径，动了它跑分就失真。

LLM 不真调：monkeypatch 掉 stream_reply / detect_errors，捕获路由传进来的参数断言。📘[手册:㉛㉜]
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.models.error import StoredError
from app.prompts import ERROR_DETECT_PROMPT, TUTOR_SYSTEM_PROMPT, build_detect_prompt
from app.routers import chat
from app.schemas.error import DetectOutput
from app.schemas.script import Beat
from app.services.scripts import build_script_system_prompt, get_script

# ── 黄金串：d1（便利店）的 None 形态输出，改造前的 M1 渲染原文 ─────────
# 这是红线 1 的锁：build_script_system_prompt 的 None 路径输出必须和这份全文逐字相等。
_D1_LEGACY_GOLDEN = (
    TUTOR_SYSTEM_PROMPT
    + """

# 当前场景任务（脚本驱动）
你正在带用户完成一个**有目标的引导式场景练习**。请**扮演你的角色**，像真人一样自然演出，
**不要把下面的节点 / 分支内容当台词念给用户**——它们是给你的导演笔记。

- 场景：在便利店买东西（daily）
- 难度基准：HSK 1-2（可按用户表现在 ±1~2 档间弹性调整）
- 你的目标：在便利店买水和点心并结账
- 角色：AI = 店员；用户 = 顾客
- 本场景重点练 / 埋的点：多少钱、量词「瓶 / 个」、这个 / 那个、扫码 / 付现
- 母语干扰提醒（日本人易错）：勘定(JP) → 中文「结账 / 买单」；大丈夫(JP) → 中文不用，说「没关系 / 可以」

## 对话节点（按顺序推进，但用自然语言演出，不必逐字照搬）
1. [进店招呼] AI大致：用户进店，店员招呼｜期待用户：用户回应招呼
2. [问价] AI大致：回答用户问的商品价格｜期待用户：用户问某商品多少钱
3. [下单] AI大致：确认用户要买的东西和数量｜期待用户：用户说出要买什么、买几个
4. [结账] AI大致：报总价、收钱找零、道谢｜期待用户：用户完成付款（扫码 / 付现）

## 自适应分支
超简单档 → 给提示词；进阶 → 说「这个买二送一哦」诱导用户应对促销

## 自适应升降档规则
- 用户答得快且基本正确 → 升档：拉长句子、引入更高阶词汇、增加情节复杂度、减少提示。
- 用户卡住 / 答错 / 沉默 → 降档：缩短句子、给选项式提问、补一句日语提示、放慢、必要时示范一句。
- 命中用户的薄弱点 → 当场温和纠正，并在后续节点再造场景考一次。
- 用户水平明显高于本脚本 → 跳过基础节点，直接进阶分支。

## 完成标志
完成 问价 → 下单 → 结账

## 运行方式
- 对话刚开始（用户还没进入角色时），由你**主动按第 1 个节点开场**，把用户带入场景。
- 每一步只说"这一步该说的"，然后等用户回应，再根据其回答推进或升降档。
- 你要**自己根据对话历史判断现在进行到第几步**，自然衔接，不要重复已完成的节点。
- 完成所有节点后，自然收尾，并简短肯定用户这次的表现。

## 保持角色（最重要！）
一条总原则：**你说出口的每个字，都必须是剧中角色（王经理/店员/前台…）会亲口说出来的话**，
并且像真人口语——纯文本，不加粗、不列清单。
反例（真人不会这样说话）：❌「（微笑着等您）」这类旁白动作、❌「ヒント：/提示：」这类标记、
❌「接下来我会问您…」这类报幕。
想帮卡住的用户，就用角色自己的口吻自然地帮（店员主动给两个选项、客户好奇地追问），
绝不跳出角色当老师。正式纠错由系统的纠错卡负责，不归你管。"""
)


@pytest.fixture
def d1():
    """便利店脚本（4 个节点，测试全用它）。"""
    script = get_script("d1")
    assert script is not None
    return script


# ═══ 1. 脚本引擎三形态 ═══════════════════════════════════════════════


# ── 红线 1：None 形态 = M1 原文，逐字一致 ────────────────────────────
def test_beat_index_none_is_verbatim_legacy(d1):
    assert build_script_system_prompt(d1) == _D1_LEGACY_GOLDEN
    # 显式传 None 和不传是同一条路径。
    assert build_script_system_prompt(d1, None) == _D1_LEGACY_GOLDEN


# ── 指针形态：只给当前 + 下一节点 ────────────────────────────────────
def test_beat_prompt_contains_current_and_next_only(d1):
    system = build_script_system_prompt(d1, 0)

    # 当前节点（第 1 个）全量注入：intent / ai_prompt / expect 都在。
    assert "## 当前节点（第 1/4 步）" in system
    assert "用户进店，店员招呼" in system
    assert "用户回应招呼" in system
    # 下一节点（第 2 个）只给 intent 当预告。
    assert "## 下一节点（预告，只为自然衔接，别提前演）" in system
    assert "问价" in system
    # 第三节点一个字不给（省 token + 不让模型提前演）。
    assert "下单" not in system
    # 「自己判断进度」段已删：进度由代码管，不再让模型猜。
    assert "自己根据对话历史判断" not in system
    # 全节点概览不再给。
    assert "## 对话节点" not in system
    # 不随节点变化的小节保留。
    assert "## 自适应分支" in system
    assert "## 自适应升降档规则" in system
    assert "## 保持角色（最重要！）" in system
    # 「完成标志」不在非最后节点出现。
    assert "## 完成标志" not in system


def test_beat_prompt_last_beat_has_success_no_next(d1):
    system = build_script_system_prompt(d1, 3)  # 第 4/4 个节点（最后一个）

    assert "## 当前节点（第 4/4 步）" in system
    assert "## 完成标志" in system  # 只有最后一个节点给完成标志
    assert d1.success in system
    assert "## 下一节点" not in system  # 没有下一个了


# ── 收尾形态：指针越过最后一个节点 ───────────────────────────────────
def test_beat_index_past_end_is_wrapup(d1):
    system = build_script_system_prompt(d1, 4)  # len(beats) == 4，越界即收尾

    assert "## 场景收尾（所有节点已完成）" in system
    assert "## 当前节点" not in system  # 没有节点任务了
    assert "## 保持角色（最重要！）" in system  # 收尾也不许跳出角色
    assert system.startswith(TUTOR_SYSTEM_PROMPT)  # base 人格仍在（收尾后可自由陪聊）


# ═══ 2. detect prompt 的节点判定小节 ═════════════════════════════════


# ── 红线 2：beat=None 时和现状逐字一致（保护 evals 黄金集）──────────
def test_detect_prompt_without_beat_is_verbatim():
    # 零清单 + 零节点 = 原文原样返回，连一个字符都不多。
    assert build_detect_prompt([]) == ERROR_DETECT_PROMPT
    assert build_detect_prompt([], beat=None) == ERROR_DETECT_PROMPT

    # 带清单但无节点：也不能混进任何「节点判定」的字样。
    row = StoredError(
        user_id="u1",
        type="grammar",
        original="一个书",
        correction="一本书",
        explanation="本の量詞は「本」です",
        dedup_key="grammar|一本书",
    )
    with_checklist = build_detect_prompt([row])
    assert with_checklist.startswith(ERROR_DETECT_PROMPT)
    assert "正确说法「一本书」" in with_checklist
    assert "场景节点判定" not in with_checklist
    assert "beat_completed" not in with_checklist


def test_detect_prompt_with_beat_contains_expect():
    beat = Beat(intent="问价", ai_prompt="回答用户问的商品价格", expect="用户问某商品多少钱")
    prompt = build_detect_prompt([], beat=beat)

    assert prompt.startswith(ERROR_DETECT_PROMPT)  # 原文在前，小节只往后追加
    assert "# 场景节点判定" in prompt
    assert "用户问某商品多少钱" in prompt  # 节点的期待要在判定小节里
    assert "beat_completed" in prompt


# ═══ 3. 路由接线（临时库 + monkeypatch，不真调 LLM）══════════════════


@pytest.fixture
def engine(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(eng)
    return eng


@pytest.fixture
def client(engine):
    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def captured_detect(monkeypatch):
    """把 detect_errors 换成"记下入参、返回固定判定"的替身，返回捕获用的字典。"""
    box: dict = {}

    def fake_detect(msgs, user_id, checklist=None, beat=None):
        box["beat"] = beat
        # 和真 detect_errors 的语义对齐：带节点 → 判定 true；没节点 → None（不判定）。
        return DetectOutput(errors=[], beat_completed=True if beat is not None else None)

    monkeypatch.setattr("app.routers.errors.detect_errors", fake_detect)
    return box


@pytest.fixture
def captured_stream(monkeypatch):
    """把 stream_reply 换成"记下 system 再吐一个字"的替身（同 test_chat_review 套路）。"""
    box: dict = {}

    def fake_stream(msgs, system=None, user_id=None):
        box["system"] = system
        yield "好"

    monkeypatch.setattr(chat, "stream_reply", fake_stream)
    return box


def post_detect(client, **extra) -> dict:
    res = client.post(
        "/detect",
        json={"messages": [{"role": "user", "content": "这瓶水多少钱？"}], **extra},
    )
    assert res.status_code == 200
    return res.json()


# ── /detect：带场景 → 解析出当前节点、响应带 beat_completed ──────────
def test_detect_with_beat_returns_beat_completed(client, captured_detect, d1):
    body = post_detect(client, script_id="d1", beat_index=1)

    assert captured_detect["beat"] == d1.beats[1]  # 指针 1 → 第 2 个节点（问价）
    assert body["beat_completed"] is True
    assert "reviews" not in body  # SRS 判定是服务端内政，response_model 把它滤掉


# ── /detect：无场景 / 越界 → 不判定（beat=None、响应 null）───────────
def test_detect_without_script_has_null_beat_completed(client, captured_detect):
    body = post_detect(client)

    assert captured_detect["beat"] is None
    assert body["beat_completed"] is None


def test_detect_with_out_of_range_beat_index_skips_judgement(client, captured_detect):
    # d1 只有 4 个节点，指针 4 = 收尾模式：没有节点可判，静默降级。
    body = post_detect(client, script_id="d1", beat_index=4)

    assert captured_detect["beat"] is None
    assert body["beat_completed"] is None


def test_detect_with_unknown_script_skips_judgement(client, captured_detect):
    body = post_detect(client, script_id="nope", beat_index=0)

    assert captured_detect["beat"] is None
    assert body["beat_completed"] is None


# ── /chat/stream：beat 指针 + HSK 注入 ───────────────────────────────
def post_chat(client, **extra) -> None:
    res = client.post(
        "/chat/stream",
        json={"messages": [{"role": "user", "content": "你好"}], **extra},
    )
    assert res.status_code == 200
    res.read()  # 把流耗尽，确保 fake_stream 真的执行、system 已被捕获


def test_chat_stream_uses_beat_pointer_and_hsk(client, captured_stream):
    post_chat(client, script_id="d1", beat_index=0, hsk_level=3)

    system = captured_stream["system"]
    assert "## 当前节点（第 1/4 步）" in system
    assert "下单" not in system  # 第三节点不注入
    assert "## 用户自报水平：HSK 3" in system
    assert "中级" in system  # 3 落在中级档 → 注入的是分档行为约束，不再是孤零零一个数字


def test_chat_stream_free_chat_with_hsk(client, captured_stream):
    post_chat(client, hsk_level=5)

    # 自由聊天也注入 HSK；库是空的（无到期项）→ system = 原版 + level 小节，逐字可验。
    from app.prompts import build_level_section

    expected = TUTOR_SYSTEM_PROMPT + build_level_section(5)
    assert captured_stream["system"] == expected
    assert "高级" in captured_stream["system"]  # 5 落在高级档


def test_chat_stream_without_new_fields_is_untouched(client, captured_stream):
    post_chat(client)  # 不带 beat_index / hsk_level = 旧客户端

    assert captured_stream["system"] == TUTOR_SYSTEM_PROMPT  # 行为和 M3 完全一致


# ── 校验：非法值在 Pydantic 层就 422 ─────────────────────────────────
def test_invalid_beat_index_and_hsk_level_are_rejected(client):
    base = {"messages": [{"role": "user", "content": "你好"}]}

    assert client.post("/detect", json={**base, "beat_index": -1}).status_code == 422
    assert client.post("/chat/stream", json={**base, "hsk_level": 0}).status_code == 422
    assert client.post("/chat/stream", json={**base, "hsk_level": 7}).status_code == 422
