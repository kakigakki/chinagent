"""提示词集中存放。按用途分文件，别处统一从 app.prompts 导入。"""

from app.prompts.detect import ERROR_DETECT_PROMPT, build_detect_prompt
from app.prompts.level import build_level_section
from app.prompts.review import build_review_section
from app.prompts.tutor import TUTOR_SYSTEM_PROMPT

__all__ = [
    "TUTOR_SYSTEM_PROMPT",
    "ERROR_DETECT_PROMPT",
    "build_detect_prompt",
    "build_level_section",
    "build_review_section",
]
