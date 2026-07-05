"""提示词集中存放。按用途分文件，别处统一从 app.prompts 导入。"""

from app.prompts.assess import ASSESS_TURN_PROMPT, FORCE_FINISH_SUFFIX
from app.prompts.custom_script import build_custom_script_prompt
from app.prompts.detect import ERROR_DETECT_PROMPT, build_detect_prompt
from app.prompts.goal_judge import GOAL_JUDGE_PROMPT
from app.prompts.level import build_level_section
from app.prompts.review import build_review_section
from app.prompts.review_quiz import REVIEW_GRADE_PROMPT, REVIEW_QUIZ_PROMPT
from app.prompts.translate import SENTENCE_TRANSLATE_PROMPT, WORD_DEFINE_PROMPT
from app.prompts.tutor import TUTOR_SYSTEM_PROMPT
from app.prompts.vocab import VOCAB_FILL_PROMPT, build_suggest_prompt, build_vocab_section
from app.prompts.vocab_judge import VOCAB_JUDGE_PROMPT

__all__ = [
    "ASSESS_TURN_PROMPT",
    "FORCE_FINISH_SUFFIX",
    "TUTOR_SYSTEM_PROMPT",
    "ERROR_DETECT_PROMPT",
    "GOAL_JUDGE_PROMPT",
    "VOCAB_JUDGE_PROMPT",
    "REVIEW_QUIZ_PROMPT",
    "REVIEW_GRADE_PROMPT",
    "build_custom_script_prompt",
    "build_detect_prompt",
    "build_level_section",
    "build_review_section",
    "VOCAB_FILL_PROMPT",
    "build_suggest_prompt",
    "build_vocab_section",
    "WORD_DEFINE_PROMPT",
    "SENTENCE_TRANSLATE_PROMPT",
]
