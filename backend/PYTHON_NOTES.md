# Python 语法手册（给懂 TS/JS 的你）

这份手册收录本后端代码里出现的、对 TS/JS 背景的人来说**容易陌生的 Python 语法**。
代码注释里凡是标了 `📘[手册:X]` 的地方，就来这里查对应小节 X。

> 阅读顺序建议：先看 ①导入 → ④生成器 → ⑤with → ②类型注解，这几个是本项目最核心的。

---

## ① 模块与导入（import）

```python
import os                       # 整个模块导进来，用 os.getenv()
from openai import OpenAI       # 只导入模块里的某个名字，直接用 OpenAI()
from .prompts import TUTOR_SYSTEM_PROMPT   # 开头的「.」= 相对导入
```

- `import os` ≈ JS 的 `import * as os from 'os'`，用时要写 `os.xxx`。
- `from x import y` ≈ JS 的 `import { y } from 'x'`，直接用 `y`。
- **相对导入** 开头的 `.`：`.prompts` 表示「当前包（app/）下的 prompts 模块」，对应文件 `app/prompts.py`。`.` = 当前包，`..` = 上一级包。
- `# noqa: E402`：告诉代码检查工具「这一行我故意违反规则（E402=import 没放在文件最顶部），别报警」。我们故意把某些 import 放在 `load_dotenv()` 之后，所以加它。

### `__init__.py` 是什么？
一个目录里只要有 `__init__.py`（哪怕是空文件），这个目录就被当成一个「**包**(package)」，可以被 `import`。`app/__init__.py` 存在，所以 `from app.llm import ...` 才成立。JS 里没有完全对应的概念（最接近的是带 `index.js` 的目录）。

---

## ② 类型注解（Type Hints）

```python
def stream_reply(messages: list[dict]):   # 参数 messages 是「字典的列表」
    ...

_client: Anthropic | None = None           # 变量类型是「Anthropic 或 None」
```

- 写法是 `名字: 类型`，和 TS 的 `name: type` 一样。
- **但 Python 的类型注解默认不强制执行**——运行时不会因为你传错类型而报错（不像 TS 编译期拦截）。它主要给编辑器、`mypy` 等工具和读代码的人看。
- `list[dict]` ≈ TS 的 `Record<string, any>[]`（字典的数组）。
- `Anthropic | None` ≈ TS 的 `Anthropic | null`。`None` 是 Python 的 null/undefined。
- 函数返回类型写在箭头后：`def f() -> str:`（本项目生成器函数省略了返回注解）。

---

## ③ f-string（字符串插值）

```python
print(f"[provider={PROVIDER} model={MODEL}]")
yield f"data: {json.dumps(obj)}\n\n"
```

- 字符串前加 `f`，里面 `{表达式}` 会被求值并插入 ≈ JS 的模板字符串 `` `...${expr}...` ``。
- 区别：Python 用 `{}`，JS 用 `${}`。
- 没有 `f` 前缀的普通字符串里，`{}` 就是普通字符，不会插值。

---

## ④ 生成器与 yield（⭐本项目核心）

```python
def stream_reply(messages):
    for text in some_stream:
        yield text          # 不是 return，而是「吐出一个值，然后暂停」
```

- **生成器函数**：函数体里有 `yield` 的函数。调用它**不会立刻执行**，而是返回一个「生成器对象」；每次外部要下一个值时，函数才从上次 `yield` 的地方继续跑。
- 这正是「流式」的基础：LLM 吐一段，我们 `yield` 一段，HTTP 立刻发一段，不用等全部生成完。
- 对比 JS：几乎等于 JS 的 `function*` + `yield`。`for text in gen:` ≈ JS 的 `for (const text of gen)`。
- **`yield from 子生成器`**：把另一个生成器的所有值「转发」出去，等价于：
  ```python
  for x in 子生成器:
      yield x
  ```
  本项目用 `yield from _stream_openai(messages)` 把具体供应商的流原样转发。

---

## ⑤ with 语句（上下文管理器）

```python
with client.messages.stream(...) as stream:
    for text in stream.text_stream:
        yield text
# 缩进块结束时，stream 会被自动「关闭/清理」
```

- `with A as b:` 进入时打开资源 `A`、绑定到 `b`，**离开缩进块时自动清理**（哪怕中途出错）。
- ≈ JS 里手动写的 `try { ... } finally { resource.close() }`，但更简洁、不会忘记关。
- 常见于：文件、网络连接、流。Anthropic 的 `messages.stream()` 必须用 `with`，因为它需要在结束时关闭连接。

---

## ⑥ 装饰器 Decorator

```python
@app.post("/chat/stream")
def chat_stream(req):
    ...
```

- `@xxx` 写在函数上方，表示「用 xxx 把下面这个函数包装/注册一下」。
- 这里 `@app.post("/chat/stream")` = 把 `chat_stream` 注册成「POST /chat/stream 的处理函数」。≈ Express 的 `app.post('/chat/stream', handler)`，只是写法是「贴在函数头上」。
- 概念上类似 TS 的装饰器 `@Component()`，但 Python 装饰器用得更普遍、更核心。

---

## ⑦ 列表推导式（List Comprehension）

```python
msgs = [{"role": m.role, "content": m.content} for m in req.messages]
```

- 一行生成新列表 ≈ JS 的 `req.messages.map(m => ({role: m.role, content: m.content}))`。
- 读法：`[ 每个元素要变成什么 for 变量 in 可迭代对象 ]`。
- 可加过滤：`[x for x in xs if 条件]` ≈ JS 的 `.filter(...).map(...)`。

---

## ⑧ 解包 *（Unpacking / 展开）

```python
full = [{"role": "system", "content": SYS}, *messages]
```

- `*messages` 把列表 `messages` 的元素「摊开」拼进新列表 ≈ JS 的展开运算符 `[head, ...messages]`。
- 字典用 `**`：`{**a, **b}` ≈ JS 的 `{...a, ...b}`。
- 函数调用里 `f(*args)` / `f(**kwargs)` 也是把列表/字典摊成参数。

---

## ⑨ global 与模块级变量、惰性初始化

```python
_client = None                  # 模块级变量（整个文件共享，像模块单例）

def _get():
    global _client              # 声明：下面要「赋值」的是外层那个 _client，不是新建局部变量
    if _client is None:
        _client = OpenAI()
    return _client
```

- Python 函数里**给一个变量赋值**，默认会创建「函数内的局部变量」。要修改函数外（模块级）的变量，必须先 `global 变量名` 声明。
- 只是**读取**外层变量不需要 `global`；只有**赋值**才需要。
- `_client = None` + 「第一次用时才 `OpenAI()`」= **惰性初始化(lazy init)**：好处是没填 API Key 时也能 import 本模块、启动服务，错误延后到真正调用时才发生。
- 变量名前的下划线 `_client`：约定俗成表示「内部/私有，别从外部用」（Python 没有真正的 private，靠约定）。

---

## ⑩ 取默认值：dict.get / os.getenv

```python
PROVIDER = os.getenv("LLM_PROVIDER", "openai")     # 环境变量没设就用 "openai"
MODEL = os.getenv("CHINAGENT_MODEL") or _DEFAULTS.get(PROVIDER, "gpt-4o")
```

- `os.getenv("X", "默认")`：读环境变量 X，没有就返回第二个参数。≈ JS 的 `process.env.X ?? '默认'`。
- `字典.get(键, 默认)`：取字典的值，键不存在就返回默认（不会像 `字典[键]` 那样报错）。
- `a or b`：a 为「假值」(None、空串、0...) 时取 b ≈ JS 的 `a || b`。

---

## ⑪ Pydantic 数据模型（BaseModel）

```python
class ChatRequest(BaseModel):
    messages: list[Message]      # 这不是「类型注解」那么简单——它声明了一个「字段」
```

- 继承 `BaseModel` 的类里，`字段名: 类型` 会被 Pydantic 当成「**数据字段**」。
- FastAPI 会用它**自动**校验请求体 JSON：字段缺失/类型不对 → 自动返回 422 错误。≈ 用 zod 定义 schema 并校验，只是写法是「类 + 注解」。
- `class 子类(父类):` = 继承 ≈ JS 的 `class Sub extends Base`。

---

## ⑫ if __name__ == "__main__"

```python
if __name__ == "__main__":
    main()
```

- 一个 `.py` 文件被**直接运行**（`python cli.py`）时，它的 `__name__` 等于 `"__main__"`；被**当模块 import** 时则等于模块名。
- 所以这行的意思是：「只有直接运行本文件时才执行 `main()`，被别人 import 时不自动跑」。JS 里没有内置等价物（Node 里近似 `require.main === module`）。

---

## ⑬ 异常处理 try / except

```python
try:
    user = input("你: ")
except (EOFError, KeyboardInterrupt):   # 同时捕获这两种异常
    print("再见！")
```

- `try / except` ≈ JS 的 `try / catch`，但关键字是 `except`。
- `except (A, B):` 用元组一次捕获多种异常类型。
- `except SomeError as e:` 把异常对象绑定到 `e`（≈ `catch (e)`，但能限定类型）。
- `finally:` 同 JS。

---

## ⑭ print 的 end 与 flush

```python
print(text, end="", flush=True)
```

- `print` 默认会在结尾加换行符 `\n`。`end=""` 改成「结尾什么都不加」，于是多次 print 会连在同一行——做打字机效果用。
- `flush=True`：立刻把内容刷到屏幕，不等缓冲区满。流式输出时必须，否则会一卡一卡地成块出现。

---

## ⑮ 生成器表达式 + next()（≈ JS 的 .find）

```python
return next((s for s in _SCRIPTS if s.id == script_id), None)
```

- `(x for x in xs if 条件)` 是「**生成器表达式**」：写法像列表推导式，但用 `()` 而不是 `[]`，它**不会一次性生成整个列表**，而是「要一个算一个」（惰性）。
- `next(生成器, 默认值)`：从生成器里取**第一个**值；取完了（没有符合的）就返回「默认值」而不报错。
- 合起来 `next((s for s in xs if cond), None)` ≈ JS 的 `xs.find(s => cond) ?? null`：找第一个满足条件的，没有就 `None`。
- 为什么不直接用列表推导式 `[s for s in xs if cond][0]`？那样会遍历整个列表再取第 0 个，且空列表取 `[0]` 会报错。生成器版本更省、更安全。

---

## ⑯ str.join（把列表拼成字符串）

```python
beats_text = "\n".join(beat_lines)     # 用换行把多行拼成一段
points_text = "、".join(script.target_points)   # 用顿号把词拼成一行
```

- 写法是 `"分隔符".join(字符串列表)`：用「分隔符」把列表里的每个字符串连起来。≈ JS 的 `arr.join('分隔符')`，只是 Python 里**分隔符在前、列表在后**（主语反过来）。
- 注意：列表里的元素**必须都是字符串**，否则报错（不像 JS 会自动转）。要拼数字得先 `str(x)`。

---

## ⑰ enumerate（遍历时同时拿到序号）

```python
for i, b in enumerate(script.beats, start=1):
    print(f"{i}. {b.intent}")
```

- `enumerate(序列)` 在遍历时把「**序号, 元素**」一对一起给你 ≈ JS 的 `arr.entries()` 或 `arr.forEach((b, i) => ...)`。
- `start=1`：序号从 1 开始（默认从 0）。这里要给节点编号 1./2./3.，所以用 1。
- `for i, b in ...`：一次解包出两个变量（序号 `i`、元素 `b`），就是「元组解包」。

---

## ⑱ 关掉某一行的类型告警（pyright: ignore / type: ignore）

```python
messages=messages,  # pyright: ignore[reportArgumentType]
```

- 类型检查器（本项目用 **pyright**）有时会对**运行时完全正确**的代码报「类型对不上」。常见于：第三方 SDK 把参数标注成很严格的 `TypedDict`，而我们传的是普通 `dict`。
- `# pyright: ignore[规则名]`：**只关掉这一行的这一条**告警（这里是 `reportArgumentType`），其它告警照常报——比一刀切更安全，不会顺手把真 bug 也藏了。
- 还有个更通用的 `# type: ignore`（mypy 也认），但它会关掉这一行的**所有**告警，不够精准。
- 心法：**能改类型就改类型，改不动（第三方标注太严）才 ignore，且一定写注释说明为什么**——否则后来人不知道这行是不是真有问题。
- 对比 TS：≈ `// @ts-expect-error` / `// @ts-ignore`。`@ts-expect-error` 更像 `pyright: ignore`（还会在「其实没错」时反过来提醒你删掉它）。

---

## ⑲ Literal 字面量类型（枚举感）

```python
from typing import Literal

ErrorType = Literal["tone", "vocab", "false_friend", "grammar", "usage"]

class ErrorRecord(BaseModel):
    type: ErrorType        # 这个字段只能是上面那 5 个字符串之一
```

- `Literal["a", "b", ...]`：限定一个值**只能取列出的那几个字面量之一** ≈ TS 的联合字面量类型 `type X = 'a' | 'b'`。
- 配合 Pydantic：传进来的 `type` 不在列表里，校验会直接报错——比单纯标 `str` 严格得多。
- 可以先 `X = Literal[...]` 起个别名，再到处复用（就像 TS 的 `type` 别名）。
- 和「运行时枚举」`enum.Enum` 的区别：`Literal` 更轻，就是给类型检查/校验用的字符串约束，不额外造对象。

---

## ⑳ TypeVar（泛型：让返回类型「跟着传入的类走」）

```python
from typing import TypeVar
from pydantic import BaseModel

_TModel = TypeVar("_TModel", bound=BaseModel)   # 一个"类型变量"，约束为 BaseModel 的子类

def complete_structured(..., response_model: type[_TModel]) -> _TModel:
    ...
```

- `TypeVar` 就是泛型的「占位类型」≈ TS 的 `<T>`。`bound=BaseModel` ≈ TS 的 `<T extends BaseModel>`。
- 妙处：`response_model: type[_TModel]) -> _TModel` 表示「**传进来什么模型类，就返回那个类的实例**」。
  传 `ErrorList` 进去，类型检查器/IDE 就知道返回值是 `ErrorList`（能自动补全 `.errors`），而不是笼统的 `BaseModel`。
- `type[_TModel]`：参数是「类本身」（`ErrorList` 这个类），不是它的实例。≈ TS 的 `new(): T` / `Type<T>`。
- 不用泛型也能跑（标成 `BaseModel` 即可），但泛型让调用处的类型更精确，是库代码的常见写法。

---

## ㉑ @property（把方法当属性用）

```python
class Settings(BaseSettings):
    chinagent_model: str | None = None

    @property
    def model(self) -> str:                       # 定义时是方法
        return self.chinagent_model or "gpt-4o"

settings.model        # 用时不加括号，像访问字段一样（不是 settings.model()）
```

- `@property` 装饰器把一个方法变成「只读属性」：调用方写 `obj.x` 而不是 `obj.x()`。
- 适合「**由其它字段算出来**」的值（这里 model = 环境变量或默认值），既能封装逻辑、又对外像普通属性。
- ≈ TS/JS 的 `get model() { ... }`（getter）。
- 想可写就再加 `@model.setter`；本项目只读，不需要。

---

## ㉒ Pydantic field_validator（字段校验 → 配合 instructor 自动重试）

```python
from pydantic import BaseModel, field_validator

class ErrorRecord(BaseModel):
    explanation: str

    @field_validator("explanation")
    @classmethod
    def _must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            raise ValueError("explanation は必ず日本語で")  # 不合规就抛
        return v                                            # 合规就原样返回
```

- `@field_validator("字段名")` + `@classmethod`：声明「校验这个字段」的方法。校验通过 `return v`，不通过 `raise ValueError(...)`。
- **威力在于配合 instructor**：结构化输出时，校验器一 raise，instructor 会把报错信息喂回给模型让它**重做**（直到合规或用尽 `max_retries`）。于是「explanation 必须是日语」这种约束**从 prompt 祈祷变成代码强制**。
- 这是把「prompt 调不稳」的问题**部分转成代码问题**的关键技巧——能写成校验的，就别只靠 prompt 嘱咐。
- ≈ zod 的 `.refine()`：定义「值必须满足的条件」，不满足就报错。

---

## ㉓ contextlib.contextmanager（用 yield 写「with 上下文」）

```python
from contextlib import contextmanager

@contextmanager
def observe_generation(name, model, messages):
    gen = open_record(...)      # ← yield 之前 = 进入 with 时执行（准备）
    try:
        yield gen               # ← 把 gen 交给 with ... as gen，然后暂停
    finally:
        gen.finish()            # ← 离开 with 块时执行（收尾）

with observe_generation(...) as gen:   # 进入：跑到 yield，拿到 gen
    gen.update(output=...)             # 块体
# 离开块：从 yield 处继续，跑收尾
```

- `with` 需要一个「上下文管理器」（要实现 `__enter__`/`__exit__`）。`@contextmanager` 让你**用一个带单个 `yield` 的普通函数**就写出来，不用写类。
- `yield` 把代码切两半：**之前=进入时**（开资源 / 计时开始），**之后=离开时**（关资源 / 计时结束、上报）。`yield` 出来的值就是 `as gen` 里的 `gen`。
- 想保证收尾一定执行（即使块里抛异常）就包 `try/finally`。本项目里 streaming 不抛异常、靠 join 收尾，所以没写 try。
- 和 ④ 生成器是同一个 `yield` 关键字，但用途不同：生成器是"产出一串值"，这里是"把控制权交出去一次、再拿回来收尾"。
- ≈ 没有直接对应；类似「自带 try/finally 的作用域」，或 React `useEffect(() => {... return cleanup})` 的「设置 + 清理」成对结构。

---

## ㉔ getattr（按名字动态取属性，取不到给默认值）

```python
usage = getattr(completion, "usage", None)        # 有 .usage 就取，没有 → None（不报错）
inp = getattr(usage, "prompt_tokens", None) or getattr(usage, "input_tokens", None)
```

- `getattr(对象, "属性名", 默认值)` = `对象.属性名`，但**属性不存在时返回默认值而不是抛 AttributeError**。
- 用途：对付「形状不确定」的对象。这里 OpenAI 的 usage 有 `prompt_tokens`、Anthropic 的有 `input_tokens`，字段名不同——用 getattr + `or` 兼容两家，谁有取谁。
- 不给默认值（`getattr(o, "x")`）就等价于 `o.x`，取不到照样抛错。
- ≈ JS 的 `obj?.x ?? 默认值`（可选链 + 空值合并），但 Python 是按**字符串名**取，所以还能 `getattr(o, 变量)` 动态决定取哪个属性。

---

## ㉕ FastAPI lifespan（应用「启动 / 关闭」钩子）

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # yield 之前：启动时逻辑（建连接池、预热……）
    yield
    # yield 之后：关闭时逻辑（关连接、flush 缓冲……）
    flush()

app = FastAPI(lifespan=lifespan)
```

- 就是 ㉓ 那个 `@contextmanager` 的**异步版**（`@asynccontextmanager` + `async def`）：`yield` 前=启动、`yield` 后=关闭，整个应用的生命周期就是这一个 with。
- FastAPI 启动时进入、收到关闭信号时离开。取代了旧的 `@app.on_event("startup"/"shutdown")`（已弃用）。
- 本项目只用关闭那半：进程退出前把 Langfuse 缓冲里的 trace `flush()` 掉，别丢最后几条。
- ≈ 服务器框架的 "onListen / onClose"，或 Vue 的 `onMounted / onUnmounted` 合并成一个函数。

---

## ㉖ SQLModel 表模型（table=True / Field / 主键 / 索引 / 外键）

```python
from datetime import UTC, datetime
from sqlmodel import Field, SQLModel

class StoredError(SQLModel, table=True):       # table=True → 映射成数据库一张表
    __tablename__ = "error_records"            # 表名（不写则默认 = 小写类名）

    id: int | None = Field(default=None, primary_key=True)   # 自增主键（None=交给数据库分配）
    user_id: str = Field(index=True, foreign_key="users.id") # 建索引 + 外键
    type: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
```

- SQLModel = **Pydantic + SQLAlchemy 合体**：声明像 Pydantic（类型注解即字段），但 `table=True` 的类会映射成数据库表。你已有的 Pydantic 知识基本直接复用。
- `Field(...)` 来自 sqlmodel（不是 pydantic 的 Field）：除了默认值，还能配 `primary_key` / `index` / `foreign_key` 等**数据库**层面的元信息。
- `id: int | None = Field(default=None, primary_key=True)`：自增主键的惯用写法——插入前是 None，数据库分配后回填。
- `default_factory=lambda: datetime.now(UTC)`：每次新建行**调用一次**取当前时间（别用 `default=datetime.now()`，那只在定义时算一次）。
- ⚠️ 类型检查小坑：`__tablename__ = "xxx"` 会被 SQLAlchemy 标成 `declared_attr` 类型，pyright 报红，加 `# type: ignore[assignment]` 即可（运行期接受字符串）。
- 和 `schemas/`（API DTO）的关系：DTO 管"对外/对 LLM 的形状 + 校验"，表模型管"库里一行长啥样"。分开，别混。
- ≈ TypeORM / Prisma 的 entity/model，但用 Python 类型注解声明。

---

## ㉗ SQLModel 增删查（Session / add / commit / select / col）

```python
from sqlmodel import Session, col, select

with Session(engine) as session:           # 一个 Session = 一段"工作单元"
    session.add(StoredError(...))           # 暂存（还没真正写库）
    session.commit()                        # 提交事务，真正落库

    obj = session.get(StoredError, 1)       # 按主键查（命中返回对象，没有返回 None）

    stmt = (select(StoredError)             # SQLAlchemy 2.x / SQLModel 的查询写法
            .where(StoredError.user_id == "u1")
            .order_by(col(StoredError.created_at).desc()))
    rows = list(session.exec(stmt).all())   # 执行并取全部
```

- `Session` 是"和数据库对话的一次会话"。本项目用 `get_session()`（FastAPI 依赖）给每个请求开一个、用完自动关。
- 写：`add()` 暂存 →`commit()` 落库（事务）。读：`get()`（按主键）或 `select().where().order_by()` → `session.exec(stmt).all()`。
- `col(Model.field)`：把字段包成"列对象"，让 `.desc()`/`.in_()` 这类**列方法**有正确类型（不写也能跑，但类型检查会抱怨）。
- `where(Model.field == x)`：这里的 `==` 不是比较布尔，而是被 SQLAlchemy 重载成"生成 SQL 条件"——别奇怪。
- ≈ TypeORM 的 `repository.find({ where, order })`，或 Prisma 的 `findMany`，只是更贴近 SQL。

---

## ㉘ @dataclass（数据类：少写样板）

```python
from dataclasses import dataclass

@dataclass
class SrsState:
    mastery_state: str
    ease_factor: float
    interval_days: float
    next_review_at: datetime

s = SrsState("to_review", 2.0, 0.0, now)   # 自动有了 __init__
print(s)                                    # 自动有了好看的 __repr__（SrsState(mastery_state=...)）
s == SrsState("to_review", 2.0, 0.0, now)   # 自动有了按字段逐个比较的 __eq__
```

- 只声明字段，`@dataclass` 就自动生成 `__init__` / `__repr__` / `__eq__` 等样板。
- ≈ TS 里只放属性的 class（外加自动构造器），但连构造器都不用自己写。
- 和 Pydantic 模型的区别：dataclass 是标准库、**不做校验/类型转换**；Pydantic 会校验。
  纯算法的"值对象/状态快照"用 dataclass 就够（如 `srs.SrsState`）；收发外部数据才用 Pydantic。

---

## ㉙ datetime + timedelta（时间点 / 时间差运算）

```python
from datetime import UTC, datetime, timedelta

now = datetime.now(UTC)              # 当前时刻（带时区，UTC）
later = now + timedelta(days=1.5)    # 时间点 + 时间长度 = 新时间点（1.5 天 = 36 小时）
delta = later - now                  # 时间点 - 时间点 = 时间长度（timedelta）
delta.total_seconds()                # 折算成秒
later > now                          # 时间点可直接比较大小
```

- `datetime` = 某个"时间点"；`timedelta` = 一段"时间长度"。点±长度=点，点−点=长度。
- `timedelta(days=...)` 接受小数（`days=0.5` 即半天）；也有 `hours= / minutes= / seconds=`。
- 带时区（`datetime.now(UTC)`）和不带时区的不能混用比较——本项目统一用 UTC。
- ≈ JS 的 `Date` + 毫秒运算，但 `timedelta` 比"手算毫秒"可读得多。

---

## ㉚ 表级约束与并发 UPSERT（__table_args__ / UniqueConstraint / IntegrityError）

```python
from sqlalchemy import UniqueConstraint

class StoredError(SQLModel, table=True):
    # 跨多列的约束没法写在单个 Field 上，用 __table_args__（一个元组）挂到表上
    __table_args__ = (UniqueConstraint("user_id", "dedup_key"),)
```

- `__table_args__`：给**整张表**加约束/配置的挂载点。单列的 `index=True / primary_key=True` 写在 `Field` 里就行，但「这**两列的组合**必须唯一」是跨列约束，只能写在这里。
- `UniqueConstraint("a", "b")`：数据库层面保证 (a, b) 组合不重复，重复插入会被数据库拒绝，SQLAlchemy 把它抛成 `IntegrityError`。
- 为什么应用层"先查再插"不够：两个并发请求都查到"没有"→ 都去插 → 没约束就出两行重复。唯一约束是数据库给你的**最后一道防线**。
- 配套的并发 UPSERT 惯用法（见 `services/error_store.py`）：

  ```python
  try:
      session.commit()          # 尝试插入
  except IntegrityError:        # 并发对手抢先插入了 → 撞约束
      session.rollback()        # 撤销这次未遂的插入（session 出错后必须先 rollback 才能继续用）
      existing = 重新查()        # 这次一定能查到对手插的那行
      # → 转成"更新"路径
  ```

- ⚠️ SQLite 不支持 `ALTER TABLE` 加约束——旧表要想加唯一约束只能重建表（学习项目直接删库文件重建最省事）。
- ≈ Prisma 的 `@@unique([a, b])` / TypeORM 的 `@Unique(["a", "b"])`。

---

## ㉛ pytest 常用件（fixture / tmp_path / monkeypatch / raises）

```python
import pytest

@pytest.fixture
def engine(tmp_path):                 # fixture 也能用别的 fixture（tmp_path 是内置的）
    eng = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    return eng

def test_something(engine):           # 参数名 = fixture 名 → pytest 自动注入
    ...

def test_db_down(monkeypatch):        # monkeypatch 也是内置 fixture
    monkeypatch.setattr(error_store, "save_errors", boom)   # 临时换掉，测完自动还原

def test_conflict():
    with pytest.raises(IntegrityError):   # 断言块里"必须抛这个异常"，不抛反而算失败
        s.commit()
```

- **fixture**：测试的"前置准备"。测试函数的**参数名和 fixture 同名**，pytest 就自动调用它并把返回值注入——不用手动 setup/teardown。fixture 里用 `yield` 的话，yield 后面就是收尾逻辑（同 ㉓ 的套路）。
- **tmp_path**：pytest 内置 fixture，给每个测试一个**独享的临时目录**（`pathlib.Path`），测完自动清理。测数据库/文件读写的标配——绝不碰真实数据。
- **monkeypatch.setattr(对象或"点路径", 假货)**：临时替换模块里的函数/属性，**测试结束自动还原**。测「LLM 挂了 / 数据库挂了」这类场景就靠它，不用真把服务搞挂。注意打点路径要打**使用方**的名字空间：`from x import f` 导入的要 patch `"使用方模块.f"`，不是 `"x.f"`。
- **pytest.raises(异常类)**：和 `with` 连用，断言块内必须抛出该异常。
- ≈ Vitest/Jest 的 `beforeEach`（fixture）+ `vi.spyOn().mockImplementation()`（monkeypatch）+ `expect(fn).toThrow()`（raises）。

---

## ㉜ FastAPI 测试（TestClient / dependency_overrides）

```python
from fastapi.testclient import TestClient
from app.main import app

def override_session():               # 签名和被覆盖的依赖一致（也是 yield 风格）
    with Session(test_engine) as session:
        yield session

app.dependency_overrides[get_session] = override_session   # 键 = 原依赖函数本身
client = TestClient(app)
res = client.post("/detect", json={...})                    # 同步调用，不用真起服务器
assert res.status_code == 200
app.dependency_overrides.clear()                            # 测完清掉，别影响别的测试
```

- **TestClient**：把 FastAPI 应用包成一个"假 HTTP 客户端"——请求不走网络、直接在进程内调路由，所以测试不需要 `uvicorn` 起服务。用法像 requests/fetch：`client.post(路径, json=请求体)`，返回带 `status_code` / `.json()` 的响应。
- 注意：不用 `with TestClient(app) as c:` 的话 **lifespan（启动/关闭钩子）不会执行**——本项目正好利用这点：测试里不触发 `init_db()`，避免动到开发库。
- **dependency_overrides**：FastAPI 依赖注入的"换零件"入口。字典的**键是原依赖函数对象**（如 `get_session`），值是替代函数——路由代码一行不改，测试时数据库就被换成了临时库。这就是依赖注入的核心好处。
- ≈ 前端测试里给组件注入 mock 的 provide/inject，或 NestJS 的 `overrideProvider`。

---

## ㉝ Pydantic model_validate + from_attributes（从 ORM 行直接映射 DTO）

```python
from pydantic import BaseModel, ConfigDict

class StoredErrorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # 开启"按属性读值"模式
    correction: str
    occurrence_count: int

row = session.get(StoredError, 1)          # 数据库行（ORM 对象，不是 dict）
dto = StoredErrorOut.model_validate(row)   # 按同名**属性**逐个读值 + 校验，生成 DTO
```

- `model_validate(数据)`：Pydantic v2 的"解析入口"——把 dict（或开了 from_attributes 后的任意对象）变成一个**经过校验**的模型实例。≈ zod 的 `schema.parse(data)`。
- 默认只接受 dict；`model_config = ConfigDict(from_attributes=True)` 后，还能接受"有同名属性的对象"（如 SQLModel/SQLAlchemy 的表行）——逐个 `getattr` 读出来再校验。
- 用途：**表模型 → 对外 DTO** 的映射一行搞定，不用手写 `Out(a=row.a, b=row.b, ...)` 的搬运样板；DTO 里没声明的字段（id / user_id 等存储细节）自动被排除。
- `model_config` 是 Pydantic v2 配置模型行为的挂载点（v1 时代是内嵌 `class Config:`）。
- ≈ NestJS 的 `plainToInstance(Dto, entity, { excludeExtraneousValues: true })`，或手写 mapper 的自动化版。

---

## ㉞ argparse（标准库的命令行参数解析）

```python
import argparse

parser = argparse.ArgumentParser(description="错误识别跑分")
parser.add_argument("--model")                          # 可选的字符串参数
parser.add_argument("--limit", type=int)                # 自动转成 int（转不了会报友好错误）
parser.add_argument("--verbose", action="store_true")   # 开关：命令行里出现就是 True
args = parser.parse_args()                              # 解析 sys.argv
args.model / args.limit / args.verbose                  # 按参数名取值（没传 = None / False）
```

- 标准库自带的 CLI 参数解析器：声明参数 → `parse_args()` → 用属性取值。
- `action="store_true"`：布尔开关的惯用写法（`--verbose` 不带值，出现即 True）。
- 自动生成 `--help`（试试 `uv run python evals/run_detect.py --help`）；传了没声明的参数会直接报错退出。
- ≈ Node 的 commander / yargs，但不用装任何东西。

---

## ㉟ typing.get_args（从 Literal 里把值取出来当运行时清单）

```python
from typing import Literal, get_args

ErrorType = Literal["tone", "vocab", "false_friend", "grammar", "usage"]
VALID_TYPES = set(get_args(ErrorType))   # {"tone", "vocab", ...} —— 普通的运行时集合
```

- `get_args(泛型别名)` 把类型参数取出来成元组：对 `Literal[...]` 就是那几个字面量值。
- 妙处：让 Literal **既当类型注解、又当校验清单**——schemas 里加一个新 type，用它做 `in` 判断的代码自动跟上，不会出现"类型改了、清单忘改"的两份真相。
- 之所以能这么干：Python 的类型对象**运行时还在**，可以反射；TS 的类型编译期就被擦除了，没有对应物（TS 里得反过来 `const arr = [...] as const` + `typeof arr[number]`）。

---

## ㊱ pathlib.Path（面向对象的路径操作）

```python
from pathlib import Path

HERE = Path(__file__).resolve().parent     # 本文件所在目录（resolve()=转成绝对路径）
p = HERE / "results" / "a.json"            # 「/」被重载成路径拼接（跨平台，自动用对分隔符）
p.parent.mkdir(exist_ok=True)              # 建目录（已存在不报错）
p.write_text("...", encoding="utf-8")      # 一行写文件（读用 read_text）
p.relative_to(HERE)                        # 算相对路径
```

- `__file__` = 当前模块自己的文件路径。`Path(__file__).parent` 是"定位到脚本旁边的资源文件"的标准姿势——不依赖"从哪个目录启动"（cwd），黄金集/结果目录都这么找。
- `Path` 对象取代 `os.path.join` 的字符串拼接；测试里的内置 fixture `tmp_path`（㉛）给的就是 Path。
- ≈ Node 的 `path.join(__dirname, ...)` + `fs.writeFileSync` 合体成一个对象。

---

## ㊲ functools.lru_cache（函数结果的进程内缓存）

```python
import functools

@functools.lru_cache(maxsize=256)
def _synthesize_cached(text: str) -> bytes:
    return _synthesize_openai(text)      # 只有缓存没命中才真正执行

_synthesize_cached("你好")               # 第一次：真调用，结果存进缓存
_synthesize_cached("你好")               # 第二次：直接回缓存，函数体根本不执行
_synthesize_cached.cache_clear()         # 清空缓存（测试里防止用例互相污染）
```

- 装饰器把函数包成「带记忆的版本」：按**参数**记住返回值，同参再调直接回缓存。LRU = Least Recently Used——满了（超过 maxsize）就淘汰**最久没被用过**的那条。
- 参数必须**可哈希**（str/int/tuple 可以；list/dict 不行——它们没法当字典的键）。
- 函数**抛异常时不缓存**：失败不会毒化缓存，下次同参重试照常真执行。
- 返回值最好是**不可变**的（bytes/str/tuple）：缓存回的是同一个对象，可变对象被某个调用方改了会殃及后续所有命中者。
- 附赠工具：`.cache_clear()` 清空、`.cache_info()` 看命中率（hits/misses）。
- 适用边界：**进程内**缓存——重启即失、多进程不共享。够用于"同一句 TTS 只合成一次"这类场景；要跨进程/持久化就得上 Redis 等外部缓存。
- ≈ JS 里手写的 memoize（lodash `_.memoize`），但自带 LRU 淘汰和命中统计。

---

## ㊳ jieba 中文分词（把连写的中文切成词）

```python
import jieba

jieba.lcut("我去银行")        # → ['我', '去', '银行']（精确模式，返回 list）
jieba.lcut("你好，世界")      # → ['你好', '，', '世界']（标点会被单独切出来）
jieba.cut("我去银行")         # → 一个生成器（要 list() 或 for 遍历）；lcut 是它 + list() 的简写
```

- 中文不像英文有空格分词，`jieba` 用内置词典 + 概率模型把连写的句子切成「词」。这是「点词查义」的地基——先得知道"哪几个字是一个词"才能让用户点。
- `lcut` = list 版 `cut`，直接返回 `list[str]`，最常用。默认**精确模式**（不产生冗余切分），适合分析/展示。
- 分出来的单元不只有词：标点、外文、空白都会作为独立单元原样返回——所以下游要自己判断"这个单元含不含汉字"（含 → 注音 + 可点；不含 → 原样输出）。
- 首次调用会**惰性加载词典**（约几百 ms，仅一次，之后走内存）；纯 Python、无外部服务/网络。
- 和 pypinyin 搭配：`jieba` 切词 → 对每个含汉字的词用 `pinyin(词, style=Style.TONE)` 出**词级**读音（整词喂进去能靠词库消歧多音字，「银行」→ háng）。

---

## 附：Python 用「缩进」表示代码块

Python 没有 `{}`，靠**缩进**（统一 4 个空格）划分代码块。冒号 `:` 后面那段缩进就是块体。缩进不一致会直接报错（`IndentationError`）。这是和 JS 最显眼的区别之一。
