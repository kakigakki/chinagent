# 技术设计：小梅自适应诊断问答测评

## 形态决策

诊断是一段**聚焦的独立交互**（问一题、答一题、自适应），不该混进聊天流、也不套现有
三面板互斥。用**居中模态浮层**（fixed overlay + 卡片）承载：打开即接管注意力，关掉后
聊天区一字不变。诊断问答**只在浮层内部状态里流转，绝不进 messages / payload**。

## 后端：无状态自适应回合接口

前端持有 Q&A 历史，每回合把「已问答」整包发来；后端只做「看历史 → 出下一题 或 收尾定档」。

### schema（`app/schemas/assess.py` 重写）

```
class QAPair(BaseModel):        # 一问一答
    question: str
    answer: str

class AssessTurnRequest(BaseModel):
    qa: list[QAPair] = Field(default_factory=list)   # 空 = 开场，返回第 1 题

class AssessTurn(BaseModel):    # 既是 LLM 输出结构，又是 API 返回形状
    done: bool                  # False=还要继续问；True=已定档
    question: str | None = None # done=False 时：小梅的下一题（中文、口语、带针对性）
    hsk_level: int | None = None  # done=True 时：1~6
    reason: str | None = None     # done=True 时：日语理由（かな交じり）
```

- 校验：`done=True` 必须带 `hsk_level`(1~6) + `reason`(含假名)；`done=False` 必须带 `question`。
  用 `@model_validator(mode="after")` 一处校验两分支（校验不过 instructor 让模型重做）。
- 旧的 `AssessRequest` / `AssessResult` 删除（无别处引用；前端同步换）。

### 服务（`app/services/assess.py` 重写）

```
def assess_turn(qa: list[QAPair]) -> AssessTurn:
    msgs = [{"role": "user", "content": _format_qa(qa)}]  # 把已问答拍成一段文本喂给 LLM
    force_finish = len(qa) >= MAX_QUESTIONS               # 到上限：prompt 里强制收尾
    system = ASSESS_TURN_PROMPT + (FORCE_FINISH_SUFFIX if force_finish else "")
    return complete_structured(msgs, system, AssessTurn)  # 默认识别档小模型
```

- `MAX_QUESTIONS = 6`（硬上限；prompt 也写「最多 6 题」，代码兜底防 LLM 不肯收）。
- `_format_qa`：把 `[{q,a}...]` 编成「第1题：… / 用户：…」的可读文本，空列表 → 提示"开场"。
- 出错不吞（同旧口径），路由转 502。

### prompt（`app/prompts/assess.py` 重写 `ASSESS_TURN_PROMPT`）

小梅口吻的诊断考官，规则明确：
- 面向日本人学中文；目标是**用尽量少的题问准 HSK 档（1~6）**。
- 从最简单开始（自我介绍 / 日常），**答得好就升档**（考具体语法点：了/把/被、复句、时间条件从句、
  抽象/成语），**卡住 / 答不上 / 明显吃力就降档或直接收尾**。
- 每题**只考一个点**、要有针对性；`question` 用小梅可爱口语中文、简短友好、一次只问一个问题。
- **最多 6 题**；信号够了就尽早 `done=true`，别硬凑。
- 定档时 `reason` 用**日语（かな交じり）**、鼓励口吻，说清依据（如「基本的な受け答えはできますが、
  複文で少しつまずきました」）。
- `FORCE_FINISH_SUFFIX`：到上限时追加「这是最后一步，**必须** done=true 给出档位与理由」。

### 路由（`app/routers/assess.py` 改）

`POST /assess/turn`（换掉旧 `POST /assess`）：body=`AssessTurnRequest` → `AssessTurn`；
LLM 抽风 → 502（日语 detail 沿用）。user_id 仅统一 dep（不落库）。

## 前端

### API（`api/assessApi.ts` 重写）

```
export interface QAPair { question: string; answer: string }
export interface AssessTurn { done: boolean; question: string | null;
  hsk_level: number | null; reason: string | null }
export async function assessTurn(qa: QAPair[]): Promise<AssessTurn>  // POST /assess/turn
```

### composable（`composables/useAssess.ts` 重写）

单例（两处入口共享）。不再需要 messages / userMessageCount / canAssess / MIN_USER_MESSAGES。

状态：`active`(浮层开关)、`running`、`error`、`qa`(QAPair[])、`question`(当前题)、
`index`(第几题，从 1)、`result`({hsk_level,reason} | null)。

动作：
- `wire(setHskLevel)`：只注入 setHskLevel（不再要 messages）。
- `start()`：重置 → `active=true` → `assessTurn([])` → 填首题（question/index=1）。
- `submit(answer)`：把 `{question, answer}` 推进 qa → `assessTurn(qa)` → 若 `done` 存 result；
  否则填下一题、index++。空答案不提交。
- `apply()`：`setHskLevel(result.hsk_level)` → `close()`。
- `close()`：`active=false` + 清状态。

### 组件（新增 `components/chat/AssessDialog.vue`，删 `AssessBanner.vue`）

fixed 居中浮层（`v-if="active"`）。三态：
1. **提问中**：小梅头像/气泡显示 `question` + 进度「第 {index} 题」+ 答案输入框（Enter 提交）+
   「跳过测评」关闭。`running` 时输入禁用 + 转圈。
2. **出结果**：「小梅：我看你大概是 **HSK {n}** 哦～（reason）」+「设为我的水平」(apply) +「再聊聊就好」(close)。
3. **出错**：内联日语错误 + 「重试」(重发当前 qa)。

样式走喫茶店 tokens（纸面卡 + 气泡），尽量原子类；浮层遮罩/居中/`@keyframes` 入场留最小 scoped CSS。
`reduced-motion` 尊重。

### onboarding 邀请（改）

保留一条轻邀请，但**不再依赖 messages ≥3**：还没设过档位（`hskLevel===null`）就在聊天区顶部显示
「要不要让小梅花一分钟测测你的水平？」→ 点击 `start()`。可做成 `AssessDialog` 内不含的一条小 banner，
或复用一个极简 invite 元素。估出并 apply 后 `hskLevel` 有值，邀请自然消失。

### App.vue 接线（改）

- `wireAssess(setHskLevel)`（去掉 messages 注入）。
- onboarding 显隐条件从「hskLevel===null && userMessageCount>=3」改为「hskLevel===null」（+可手动 dismiss）。
- 挂 `<AssessDialog />`（浮层，与三面板/对话并存，靠 `active` 自控显隐，放在根容器层级即可）。
- 设置里入口（`SettingsRows.vue`）「测评我的水平」改为调 `start()`（去掉 canAssess/结果内联那套）。

## 兼容 / 回滚

- 纯替换，无 DB 变更、无迁移。
- 旧 `/assess`(POST messages) 无外部消费者（仅前端自用），直接换成 `/assess/turn`。
- 回滚 = 还原这批文件；不影响 chat / detect / vocab / scripts。
