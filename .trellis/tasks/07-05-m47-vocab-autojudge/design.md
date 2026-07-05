# 技术设计：生词自动判定（独立判官，镜像 goal_judge）

## 后端

### prompt（`app/prompts/vocab_judge.py`）
`VOCAB_JUDGE_PROMPT`：独立于 detect。说明「这是中文学习对话。下面是用户正在学的生词（已编号）。
看对话，判断用户**本人在这句里自然且正确地用上了**哪些词——必须是主动、正确、语境自然地用出来
（不是老师用的、不是拼错/用错、不是只提到字面），**宁可漏判也别误判**。返回用对的词的编号列表。」中文。
出口 `app/prompts/__init__.py` 若统一 re-export 则登记。

### service（`app/services/vocab_judge.py`，镜像 goal_judge）
```
class VocabUsage(BaseModel):
    used_indices: list[int]   # 1-based，模型好数；越界/重复/负数服务层过滤

def judge_vocab_usage(messages: list[Message], candidates: list[str]) -> list[str]:
    if not candidates: return []                  # 无候选 → 不调 LLM
    numbered = "\n".join(f"{i}. {w}" ...)         # 候选词编号
    convo = [{"role","content"} ...] + 追加一条 user 把编号清单交给判官
    usage = complete_structured(convo, VOCAB_JUDGE_PROMPT, VocabUsage)  # 默认识别档
    idxs = {i-1 for i in usage.used_indices if 1<=i<=len(candidates)}
    return [candidates[i] for i in sorted(idxs)]  # 命中的原词
```
出错**不吞**（抛给路由 catch）。

### schema（`app/schemas/vocab.py` 增）
- `VocabCheckRequest { messages: list[Message] }`（复用 chat.Message）
- `VocabCheckResult { reviewed: list[str] }`（本轮被判"用对"并推进 SRS 的词，供前端可选刷新）

### 路由（`app/routers/vocab.py` 增）
`POST /vocab/check`：
- 候选 = 该用户 `list_vocab` 里 `mastery_state != "mastered"` 的 word（上限 ~30，防 prompt 过长）。
- 无候选 → 直接 `VocabCheckResult(reviewed=[])`（不调 LLM）。
- 否则 `judge_vocab_usage(req.messages, candidates)` → `mark_reviewed(session, user_id, matched, now)` → 返回 `reviewed=matched`。
- **try/except 包起来**：任何异常 → 返回 `reviewed=[]`（记 warning，不 raise）——判定绝不打断对话。

## 前端

### api（`api/vocabApi.ts` 增）
`checkVocabUsage(messages: ChatMessage[]): Promise<string[]>` → POST /vocab/check，取 `reviewed`。

### useChat.send（自由聊天并行）
在 `send()` 里、`scriptId === null`（自由聊天）时，和 detect 并排 fire-and-forget：
```
if (!scriptId.value) {
  checkVocabUsage(payload).catch(() => {})   // 静默：推进在后端，前端无需反应
}
```
不 await、不改 UI（生词面板下次打开自然刷新）。脚本模式不调。

## 兼容 / 回滚
- 纯附加：新 prompt/schema/service/endpoint + 前端一处并行调用。detect/beat/目标判官零改动。
- 无候选时零 LLM 成本；失败静默降级。
- 回滚 = 还原这批文件。

## 验证
- 后端：起服务 / import，构造「有未掌握生词 + 用户句子正确用了其中一个」→ judge 返回该词；
  mark_reviewed 后该词 SRS 前进（next_review_at 拉长 / mastery 进档）。无候选 → 空、不调 LLM。
- 前端 build 过；自由聊天发一句 → Network 里有 /vocab/check（有生词时）；脚本模式无此调用。
- 全量 pytest 绿（尤其 detect 未被动）。
