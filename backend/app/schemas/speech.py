"""语音/拼音相关的请求与响应模型（M3.5）。

/tts 和 /pinyin 两个端点的形状都在这里。和 chat.py / error.py 一样：
routers/ 拿它做请求校验（长度上限在校验层直接 422 拦下），services/ 拿它当数据形状。

📘 本文件涉及的难语法：② 类型注解 / ⑪ Pydantic模型 —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel, Field


class TtsRequest(BaseModel):
    # 要合成的文本。max_length=300：TTS 按字符计费，超长文本（整篇粘贴进来）直接 422
    # 拒绝——成本防线（PRD §7），正常对话一句话远够用。min_length=1 拦空串。
    text: str = Field(min_length=1, max_length=300)


class PinyinRequest(BaseModel):
    # 拼音标注是纯本地计算（pypinyin，无 LLM 调用），上限可以宽松些（2000 字防滥用即可）。
    text: str = Field(min_length=1, max_length=2000)


class PinyinToken(BaseModel):
    """逐字对齐的拼音 token：原文一个字符对应一个 token。

    t = 单个字符（汉字、标点、假名、空格……全都逐字给）；
    p = 该字的拼音（带声调符号，如 nǐ）；非汉字一律 None——前端据此决定
        「套 <ruby> 注音」还是「原样输出」。
    """

    t: str
    p: str | None


class PinyinResponse(BaseModel):
    tokens: list[PinyinToken]
