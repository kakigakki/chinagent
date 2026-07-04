"""M3.1 beat 状态机的测试：脚本引擎三形态 + detect 节点判定 + 路由接线 + HSK 注入。

两条**兼容红线**（M3.1 的回滚保险，必须用测试锁死）：
1. build_script_system_prompt(script, beat_index=None) 保持 M1 时代的**结构**
   ——M5 脚本库重构后不再逐字比对（d1 内容/等级会随重构变），改成**结构断言**：
   全部 beats 文案齐全、含「自己根据对话历史判断」段、不含「## 当前节点」。d1 仍保 4 个节点。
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


@pytest.fixture
def d1():
    """便利店脚本（4 个节点，测试全用它）。"""
    script = get_script("d1")
    assert script is not None
    return script


# ═══ 1. 脚本引擎三形态 ═══════════════════════════════════════════════


# ── 红线 1：None 形态 = M1 的无状态结构（改结构断言，不再逐字锁 d1 内容）──
def test_beat_index_none_keeps_legacy_structure(d1):
    system = build_script_system_prompt(d1)
    # 显式传 None 和不传是同一条路径。
    assert system == build_script_system_prompt(d1, None)

    # 基础人格底座仍在。
    assert system.startswith(TUTOR_SYSTEM_PROMPT)
    # 全量节点概览：d1 的 4 个 beat 的 intent / ai_prompt / expect 全部出现在文案里。
    assert "## 对话节点" in system
    for beat in d1.beats:
        assert beat.intent in system
        assert beat.ai_prompt in system
        assert beat.expect in system
    # M1 老行为的标志：让模型「自己根据对话历史判断进度」的那段还在。
    assert "自己根据对话历史判断" in system
    # None 形态是无状态的：不该出现指针形态才有的「## 当前节点」小节。
    assert "## 当前节点" not in system
    # 场景元信息 + 保持角色小节照旧。
    assert f"场景：{d1.title}（{d1.category}）" in system
    assert "## 保持角色（最重要！）" in system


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
