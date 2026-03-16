# LangGraph 框架完整文档

## 目录
1. [核心框架文件和用途](#1-核心框架文件和用途)
2. [节点、边、START、END 和条件路由的工作原理](#2-节点边start-end-和条件路由的工作原理)
3. [状态管理和图构建机制](#3-状态管理和图构建机制)
4. [主要功能特性](#4-主要功能特性)
5. [示例实现](#5-示例实现)
6. [关键文件位置总结](#6-关键文件位置总结)

---

## 1. 核心框架文件和用途

### 核心位置
**主目录:** `F:\AgentTeams\langgraph-main\libs\langgraph\langgraph\`

### 1.1 图构建核心

#### StateGraph - 状态图构建器
**文件:** `graph/state.py` (1752 行)

**核心类:**
- `StateGraph`: 用于创建有状态图的主要构建器类
- `CompiledStateGraph`: StateGraph 的可执行编译版本

**主要方法:**
```python
class StateGraph:
    def __init__(self, state_schema: type, context_schema: type = None):
        """初始化状态图"""

    def add_node(self, key: str, action: Callable) -> Self:
        """添加节点到图中"""

    def add_edge(self, start_key: str, end_key: str) -> Self:
        """添加简单边"""

    def add_conditional_edges(
        self,
        source: str,
        path: Callable,
        path_map: dict[str, str] = None
    ) -> Self:
        """添加条件边（路由）"""

    def compile(
        self,
        checkpointer: Checkpointer = None,
        interrupt_before: list[str] = None,
        interrupt_after: list[str] = None,
        debug: bool = False
    ) -> CompiledStateGraph:
        """编译图为可执行版本"""
```

**代码位置:** `graph/state.py:293-786`

**节点签名支持:**
```python
# 基础签名
def node(state: State) -> dict: ...

# 带配置
def node(state: State, config: RunnableConfig) -> dict: ...

# 带流写入器
def node(state: State, *, writer: StreamWriter) -> dict: ...

# 带存储
def node(state: State, *, store: BaseStore) -> dict: ...

# 带运行时上下文
def node(state: State, *, runtime: Runtime[Context]) -> dict: ...
```

#### MessageGraph - 消息图
**文件:** `graph/message.py` (372 行)

**核心功能:**
```python
def add_messages(left: list, right: list) -> list:
    """合并消息列表的归约函数"""
    # 代码位置: graph/message.py:45-180

class MessagesState(TypedDict):
    """消息状态的 TypedDict"""
    messages: Annotated[list, add_messages]

class MessageGraph(StateGraph):
    """基于消息的图的便捷类"""
    # 代码位置: graph/message.py:200-372
```

#### 节点协议定义
**文件:** `graph/_node.py`

**核心类型:**
```python
StateNode = Union[
    Callable[[State], dict],
    Callable[[State, RunnableConfig], dict],
    # ... 其他签名
]

@dataclass
class StateNodeSpec:
    """存储节点元数据的数据类"""
    runnable: Runnable
    input_schema: type
    retry_policy: RetryPolicy | None
    cache_policy: CachePolicy | None
    ends: dict[str, str] | None
    defer: bool
```

#### 条件路由逻辑
**文件:** `graph/_branch.py`

**核心结构:**
```python
class BranchSpec(NamedTuple):
    """分支规范"""
    path: Runnable  # 确定路由的可运行对象
    ends: dict[str, str]  # 路径结果到节点名称的映射
    input_schema: type  # 推断的输入模式

# 代码位置: graph/_branch.py:83-226
def _get_branch_path_input_schema(path: Callable) -> type:
    """从分支函数推断输入模式"""
```

### 1.2 执行引擎 (Pregel)

#### Pregel 主引擎
**文件:** `pregel/main.py` (3667 行)

**核心类:**
```python
class Pregel(Runnable):
    """实现 PregelProtocol 的主执行类"""

    def invoke(self, input: dict, config: RunnableConfig = None) -> dict:
        """同步单次执行"""
        # 代码位置: pregel/main.py:1200-1250

    def stream(self, input: dict, config: RunnableConfig = None):
        """流式执行"""
        # 代码位置: pregel/main.py:1300-1450

    async def ainvoke(self, input: dict, config: RunnableConfig = None) -> dict:
        """异步单次执行"""
        # 代码位置: pregel/main.py:1500-1550

    async def astream(self, input: dict, config: RunnableConfig = None):
        """异步流式执行"""
        # 代码位置: pregel/main.py:1600-1750
```

**NodeBuilder - 节点构建器:**
```python
class NodeBuilder:
    """使用流畅 API 构建节点的构建器"""
    # 代码位置: pregel/main.py:948-987
```

#### 执行循环
**文件:** `pregel/_loop.py` (1423 行)

**核心类:**
```python
class PregelLoop:
    """同步执行循环"""
    # 代码位置: pregel/_loop.py:50-700

class AsyncPregelLoop:
    """异步执行循环"""
    # 代码位置: pregel/_loop.py:750-1423
```

**功能:**
- 逐步执行
- 检查点保存
- 中断处理
- 任务调度

#### 图算法实现
**文件:** `pregel/_algo.py` (1233 行)

**核心函数:**
```python
class PregelTaskWrites(NamedTuple):
    """任务写入的命名元组"""
    name: str
    writes: list[tuple[str, Any]]
    triggers: list[str]

def should_interrupt(
    checkpoint: Checkpoint,
    interrupt_nodes: list[str],
    tasks: list[PregelTask]
) -> bool:
    """确定图是否应该中断"""
    # 代码位置: pregel/_algo.py:100-150

def prepare_next_tasks(
    checkpoint: Checkpoint,
    processes: dict,
    channels: dict,
    managed: dict,
    config: RunnableConfig,
    step: int
) -> list[PregelTask]:
    """准备下一步的任务"""
    # 代码位置: pregel/_algo.py:200-450

def apply_writes(
    checkpoint: Checkpoint,
    channels: dict,
    tasks: list[PregelTask],
    checkpointer: BaseCheckpointSaver
) -> Checkpoint:
    """将通道写入应用到检查点"""
    # 代码位置: pregel/_algo.py:500-700
```

#### 通道读取
**文件:** `pregel/_read.py` (277 行)

```python
class ChannelRead(Runnable):
    """从通道读取的可运行对象"""
    # 代码位置: pregel/_read.py:30-150

@dataclass
class PregelNode:
    """节点组件的容器"""
    channels: list[str]  # 输入通道
    triggers: list[str]  # 触发器
    bound: Runnable  # 绑定的可运行对象
    writers: list[ChannelWrite]  # 输出写入器
    # 代码位置: pregel/_read.py:180-277
```

#### 通道写入
**文件:** `pregel/_write.py`

```python
class ChannelWrite(Runnable):
    """写入通道的可运行对象"""

class ChannelWriteEntry(NamedTuple):
    """写入规范的命名元组"""
    channel: str
    value: Any
    skip_none: bool

PASSTHROUGH = object()  # 传递值的标记
```

#### 检查点管理
**文件:** `pregel/_checkpoint.py`

```python
def empty_checkpoint() -> Checkpoint:
    """创建空检查点"""

def create_checkpoint(
    checkpoint: Checkpoint,
    channels: dict,
    step: int
) -> Checkpoint:
    """从通道创建检查点"""

def channels_from_checkpoint(checkpoint: Checkpoint) -> dict:
    """从检查点恢复通道"""

def copy_checkpoint(checkpoint: Checkpoint) -> Checkpoint:
    """深拷贝检查点"""
```

#### 任务执行
**文件:** `pregel/_runner.py` (768 行)

```python
class PregelRunner:
    """执行单个任务"""
    # 代码位置: pregel/_runner.py:50-768
    # 处理重试、缓存、错误处理
```

#### 协议定义
**文件:** `pregel/protocol.py` (288 行)

```python
class PregelProtocol(Protocol):
    """图执行的接口"""

StreamChunk = tuple[int, str, Any]  # (step, mode, data)

class StreamProtocol(Protocol):
    """流处理器协议"""
```

### 1.3 状态和通道

#### 基础通道接口
**文件:** `channels/base.py`

```python
class BaseChannel(ABC):
    """所有通道的抽象基类"""

    @abstractmethod
    def get(self) -> Any:
        """获取当前值"""

    @abstractmethod
    def update(self, values: list[Any]) -> bool:
        """更新通道"""

    @abstractmethod
    def checkpoint(self) -> Any:
        """创建检查点"""

    @abstractmethod
    def from_checkpoint(cls, checkpoint: Any) -> Self:
        """从检查点恢复"""
```

#### LastValue 通道
**文件:** `channels/last_value.py`

```python
class LastValue(BaseChannel):
    """存储单个最新值"""
    # 如果一步中有多个更新则引发错误
```

#### 二元运算符聚合
**文件:** `channels/binop.py`

```python
class BinaryOperatorAggregate(BaseChannel):
    """应用二元运算符（例如 operator.add）"""
    # 用于归约器，如 Annotated[list, operator.add]
```

#### Topic 通道
**文件:** `channels/topic.py`

```python
class Topic(BaseChannel):
    """发布/订阅风格的通道，支持多个发布者"""
```

#### 其他通道类型
- **EphemeralValue** (`channels/ephemeral_value.py`): 不跨步骤持久化的值
- **NamedBarrierValue** (`channels/named_barrier_value.py`): 屏障同步
- **AnyValue** (`channels/any_value.py`): 接受任何类型的值
- **UntrackedValue** (`channels/untracked_value.py`): 不包含在检查点中的值

### 1.4 类型和常量

#### 核心类型定义
**文件:** `types.py` (872 行)

**Send - 动态路由:**
```python
@dataclass(frozen=True)
class Send:
    """发送数据包到特定节点"""
    node: str  # 目标节点
    arg: Any  # 自定义状态
    # 代码位置: types.py:574-647
```

**Command - 控制流命令:**
```python
@dataclass(frozen=True)
class Command:
    """控制流命令"""
    graph: str | None = None  # 目标图
    update: dict | None = None  # 状态更新
    resume: dict | None = None  # 恢复值
    goto: str | list[str] | None = None  # 下一个节点
    # 代码位置: types.py:653-699
```

**Interrupt - 中断信息:**
```python
@dataclass(frozen=True)
class Interrupt:
    """人机交互的中断信息"""
    value: Any  # 向客户端显示的值
    id: str  # 唯一中断 ID
    # 代码位置: types.py:446-500
```

**StateSnapshot - 状态快照:**
```python
@dataclass
class StateSnapshot:
    """执行点的状态快照"""
    values: dict
    next: tuple[str, ...]
    config: RunnableConfig
    metadata: CheckpointMetadata
    created_at: str
    parent_config: RunnableConfig | None
    # 代码位置: types.py:350-400
```

**RetryPolicy - 重试策略:**
```python
@dataclass
class RetryPolicy:
    """重试配置"""
    initial_interval: float = 0.5
    backoff_factor: float = 2.0
    max_interval: float = 128.0
    max_attempts: int = 3
    jitter: bool = True
    retry_on: type[Exception] | tuple[type[Exception], ...] = Exception
    # 代码位置: types.py:404-439
```

**CachePolicy - 缓存策略:**
```python
@dataclass
class CachePolicy:
    """缓存配置"""
    key_func: Callable[[Any], Hashable]
    ttl: float | None = None
    # 代码位置: types.py:441-444
```

**流类型:**
```python
# 代码位置: types.py:118-132
StreamPart = Union[
    ValuesStreamPart,
    UpdatesStreamPart,
    MessagesStreamPart,
    CustomStreamPart,
    DebugStreamPart
]
```

#### 常量
**文件:** `constants.py`

```python
START = sys.intern("__start__")  # 入口点标记
END = sys.intern("__end__")      # 出口点标记
TAG_HIDDEN = "langsmith:hidden"  # 从跟踪中隐藏
TAG_NOSTREAM = "nostream"        # 禁用流式传输
```

### 1.5 运行时和上下文

#### 运行时上下文
**文件:** `runtime.py` (150+ 行)

```python
@dataclass
class Runtime(Generic[Context]):
    """提供上下文、存储、流写入器的运行时"""
    context: Context
    store: BaseStore | None
    stream_writer: StreamWriter
    previous: dict | None
    # 代码位置: runtime.py:20-80

def get_runtime() -> Runtime:
    """检索当前运行时"""
    # 注入到节点中以访问上下文和存储
    # 代码位置: runtime.py:90-150
```

#### 托管值
**文件:** `managed/base.py`

```python
class ManagedValue(ABC):
    """托管值的抽象基类"""

def is_managed_value(value: Any) -> bool:
    """托管值的类型保护"""
```

### 1.6 检查点

#### 检查点接口
**文件:** `checkpoint/base/__init__.py`

**Checkpoint 结构:**
```python
class Checkpoint(TypedDict):
    """检查点数据结构"""
    v: int  # 版本
    id: str  # 唯一单调 ID
    ts: str  # ISO 8601 时间戳
    channel_values: dict[str, Any]  # 当前通道值
    channel_versions: dict[str, int]  # 每个通道的版本
    versions_seen: dict[str, dict]  # 每个节点看到的版本
    updated_channels: list[str] | None  # 此步骤中更新的通道
```

**CheckpointTuple:**
```python
class CheckpointTuple(NamedTuple):
    """检查点元组"""
    config: RunnableConfig
    checkpoint: Checkpoint
    metadata: CheckpointMetadata
    parent_config: RunnableConfig | None
```

**BaseCheckpointSaver:**
```python
class BaseCheckpointSaver(ABC):
    """检查点实现的抽象基类"""

    @abstractmethod
    def get(self, config: RunnableConfig) -> CheckpointTuple | None:
        """获取检查点"""

    @abstractmethod
    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata
    ) -> RunnableConfig:
        """保存检查点"""

    @abstractmethod
    def list(
        self,
        config: RunnableConfig,
        filter: dict = None,
        before: RunnableConfig = None,
        limit: int = None
    ) -> Iterator[CheckpointTuple]:
        """列出检查点"""
```

**CheckpointMetadata:**
```python
class CheckpointMetadata(TypedDict, total=False):
    """检查点元数据"""
    source: str  # 来源（input/loop/update）
    step: int  # 步骤编号
    writes: dict  # 写入操作
    parents: dict  # 父检查点
    run_id: str  # 运行 ID
```

**检查点实现:**
- **InMemorySaver** (`checkpoint/memory/__init__.py`): 内存中检查点
- **PostgresSaver** (`checkpoint-postgres/langgraph/checkpoint/postgres/`): PostgreSQL 持久化
- **SqliteSaver** (`checkpoint-sqlite/langgraph/checkpoint/sqlite/`): SQLite 持久化

---

## 2. 节点、边、START、END 和条件路由的工作原理

### 2.1 节点定义和注册

**文件位置:** `graph/state.py:293-786`

#### 节点签名

LangGraph 支持多种节点函数签名：

```python
# 1. 基础签名 - 只接收状态
def node(state: State) -> dict:
    return {"key": "value"}

# 2. 带配置 - 接收状态和配置
def node(state: State, config: RunnableConfig) -> dict:
    thread_id = config["configurable"]["thread_id"]
    return {"key": "value"}

# 3. 带流写入器 - 可以写入自定义流数据
def node(state: State, *, writer: StreamWriter) -> dict:
    writer({"custom": "data"})
    return {"key": "value"}

# 4. 带存储 - 访问持久化存储
def node(state: State, *, store: BaseStore) -> dict:
    memory = store.get(("users",), "user_123")
    return {"key": "value"}

# 5. 带运行时上下文 - 访问完整运行时
def node(state: State, *, runtime: Runtime[Context]) -> dict:
    user_id = runtime.context.user_id
    runtime.stream_writer({"event": "processing"})
    return {"key": "value"}
```

#### 添加节点

**代码位置:** `graph/state.py:788-840`

```python
from langgraph.graph import StateGraph

builder = StateGraph(State)

# 方法 1: 指定名称
builder.add_node("node_name", node_function)

# 方法 2: 自动使用函数名
builder.add_node(node_function)  # 使用 node_function.__name__

# 方法 3: 带输入模式
builder.add_node("custom_name", node_function, input_schema=CustomInput)

# 方法 4: 带重试策略
builder.add_node("risky_node", node_function, retry_policy=RetryPolicy(max_attempts=3))

# 方法 5: 带缓存策略
builder.add_node("expensive_node", node_function, cache_policy=CachePolicy(ttl=3600))
```

#### 节点存储

节点存储在 `StateGraph.nodes` 字典中，作为 `StateNodeSpec` 对象：

```python
@dataclass
class StateNodeSpec:
    runnable: Runnable  # 强制转换为 Runnable
    input_schema: type  # 节点输入的类型
    retry_policy: RetryPolicy | None  # 重试配置
    cache_policy: CachePolicy | None  # 缓存配置
    ends: dict[str, str] | None  # 可能的目标（用于 Command 返回类型）
    defer: bool  # 是否延迟执行
```

### 2.2 边定义

**文件位置:** `graph/state.py:788-840`

#### 简单边

```python
from langgraph.graph import START, END

# 入口点 - 从 START 到节点
builder.add_edge(START, "node_a")

# 顺序执行 - 从一个节点到另一个节点
builder.add_edge("node_a", "node_b")

# 出口点 - 从节点到 END
builder.add_edge("node_b", END)

# 等待多个节点 - 扇入模式
builder.add_edge(["node_a", "node_b"], "node_c")
```

#### 边存储

- **单边:** 存储在 `StateGraph.edges` 集合中，作为元组 `(start, end)`
- **多起始节点:** 存储在 `StateGraph.waiting_edges` 集合中，作为 `(tuple[starts], end)`

### 2.3 条件路由

**文件位置:** `graph/_branch.py:83-226`

#### 基础条件路由

```python
def route_function(state: State) -> str:
    """根据状态返回下一个节点名称"""
    if state["value"] > 10:
        return "high"
    return "low"

builder.add_conditional_edges(
    "node_a",  # 源节点
    route_function,  # 路由函数
    path_map={"high": "node_b", "low": "node_c"}  # 路径映射
)
```

#### 类型推断路由

使用 `Literal` 类型自动推断路径映射：

```python
from typing import Literal

def route_function(state: State) -> Literal["high", "low"]:
    return "high" if state["value"] > 10 else "low"

# path_map 自动推断
builder.add_conditional_edges("node_a", route_function)
```

#### Send 动态路由

**文件位置:** `types.py:574-647`

使用 `Send` 实现动态路由和 Map-Reduce 模式：

```python
from langgraph.types import Send

def route_function(state: State) -> list[Send]:
    """为每个项目发送到处理节点"""
    return [
        Send("process_item", {"item": item})
        for item in state["items"]
    ]

builder.add_conditional_edges(START, route_function)
```

#### 分支存储

分支存储在 `StateGraph.branches` defaultdict 中，作为 `BranchSpec` 对象：

```python
class BranchSpec(NamedTuple):
    path: Runnable  # 确定路由的可运行对象
    ends: dict[str, str]  # 路径结果到节点名称的映射
    input_schema: type  # 推断的输入模式
```

### 2.4 START 和 END 常量

**文件位置:** `constants.py`

```python
import sys

START = sys.intern("__start__")  # 虚拟入口节点
END = sys.intern("__end__")      # 虚拟出口节点
```

**工作原理:**
- `START` 是触发初始节点的虚拟节点
- `END` 是终止执行的虚拟节点
- 从 `START` 的边定义入口点
- 到 `END` 的边定义出口点

**使用示例:**
```python
builder = StateGraph(State)
builder.add_node("node_a", node_a)
builder.add_node("node_b", node_b)

# START -> node_a: node_a 是入口点
builder.add_edge(START, "node_a")

# node_a -> node_b: 顺序执行
builder.add_edge("node_a", "node_b")

# node_b -> END: node_b 是出口点
builder.add_edge("node_b", END)

graph = builder.compile()
```

### 2.5 条件路由的完整示例

**示例 1: 简单条件路由**

```python
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    value: int
    result: str

def node_a(state: State) -> dict:
    return {"value": state["value"] + 1}

def node_high(state: State) -> dict:
    return {"result": "high"}

def node_low(state: State) -> dict:
    return {"result": "low"}

def should_continue(state: State) -> str:
    if state["value"] > 10:
        return "high"
    return "low"

builder = StateGraph(State)
builder.add_node("node_a", node_a)
builder.add_node("node_high", node_high)
builder.add_node("node_low", node_low)

builder.add_edge(START, "node_a")
builder.add_conditional_edges(
    "node_a",
    should_continue,
    {"high": "node_high", "low": "node_low"}
)
builder.add_edge("node_high", END)
builder.add_edge("node_low", END)

graph = builder.compile()
result = graph.invoke({"value": 5})
# {'value': 6, 'result': 'low'}
```

**示例 2: 循环路由**

```python
from typing import Literal

def should_continue(state: State) -> Literal["continue", "end"]:
    if state["count"] < 3:
        return "continue"
    return "end"

builder.add_conditional_edges(
    "translator",
    should_continue,
    {
        "continue": "translator",  # 循环回自己
        "end": END
    }
)
```

---

## 3. 状态管理和图构建机制

### 3.1 状态模式定义

**文件位置:** `graph/state.py:115-250`

#### TypedDict 状态

```python
from typing import Annotated
from typing_extensions import TypedDict
import operator

class State(TypedDict):
    # 简单值 - 使用 LastValue 通道
    count: int
    name: str

    # 列表归约 - 使用 BinaryOperatorAggregate
    items: Annotated[list, operator.add]

    # 消息归约 - 使用 add_messages
    messages: Annotated[list, add_messages]
```

#### Pydantic 模型状态

```python
from pydantic import BaseModel
from typing import Annotated

class State(BaseModel):
    count: int
    items: Annotated[list[str], operator.add]
```

#### 数据类状态

```python
from dataclasses import dataclass
from typing import Annotated

@dataclass
class State:
    count: int
    items: Annotated[list[str], operator.add]
```

### 3.2 通道创建

**文件位置:** `graph/state.py:260-290`

```python
def _add_schema(self, schema: type[Any], /, allow_managed: bool = True) -> None:
    """从模式创建通道"""
    channels, managed, type_hints = _get_channels(schema)
    # 根据类型提示和注解创建通道
    # LastValue 用于简单类型
    # BinaryOperatorAggregate 用于带运算符的 Annotated
    # Topic 用于列表类型
```

**通道类型映射:**

| 状态定义 | 通道类型 | 行为 |
|---------|---------|------|
| `count: int` | LastValue | 单个值，每步一次更新 |
| `items: Annotated[list, operator.add]` | BinaryOperatorAggregate | 多次更新用运算符聚合 |
| `messages: Annotated[list, add_messages]` | BinaryOperatorAggregate | 使用自定义归约函数 |
| `temp: EphemeralValue[str]` | EphemeralValue | 不跨步骤持久化 |

### 3.3 编译过程

**文件位置:** `graph/state.py:1038-1193`

```python
def compile(
    self,
    checkpointer: Checkpointer = None,
    cache: BaseCache | None = None,
    store: BaseStore | None = None,
    interrupt_before: All | list[str] | None = None,
    interrupt_after: All | list[str] | None = None,
    debug: bool = False,
    name: str | None = None,
) -> CompiledStateGraph:
    """编译图为可执行版本"""
```

**编译步骤:**

1. **验证图结构**
   - 检查所有节点是否已定义
   - 验证边的有效性
   - 确保没有孤立节点

2. **创建输出通道规范**
   - 确定每个节点的输出通道
   - 设置通道映射

3. **创建 CompiledStateGraph**
   - 继承自 Pregel
   - 包含所有节点和边信息

4. **附加节点**
   - 通过 `attach_node()` 附加所有节点
   - 创建 PregelNode 对象

5. **附加边**
   - 通过 `attach_edge()` 附加所有边
   - 设置触发器

6. **附加分支**
   - 通过 `attach_branch()` 附加所有分支
   - 创建条件路由逻辑

7. **验证编译图**
   - 最终验证
   - 返回可执行图

**结果:** `CompiledStateGraph` 实现 Runnable 接口，具有以下方法：
- `invoke()`: 单次同步执行
- `stream()`: 流式执行并更新
- `batch()`: 批处理
- `ainvoke()`, `astream()`, `abatch()`: 异步版本

### 3.4 状态更新机制

#### 节点返回值

节点可以返回部分状态更新：

```python
def node(state: State) -> dict:
    # 只更新特定键
    return {"count": state["count"] + 1}
```

#### 归约器聚合

对于带归约器的字段，多个更新会被聚合：

```python
# 状态定义
class State(TypedDict):
    items: Annotated[list, operator.add]

# 节点 A 返回
def node_a(state: State) -> dict:
    return {"items": [1, 2]}

# 节点 B 返回
def node_b(state: State) -> dict:
    return {"items": [3, 4]}

# 如果 A 和 B 并行执行，最终状态:
# {"items": [1, 2, 3, 4]}  # operator.add 聚合
```

#### Command 更新

**文件位置:** `types.py:653-699`

使用 `Command` 进行高级状态更新：

```python
from langgraph.types import Command

def node(state: State) -> Command:
    return Command(
        update={"counter": state["counter"] + 1},
        goto="next_node"
    )
```

---

## 4. 主要功能特性

### 4.1 检查点和状态持久化

**文件位置:** `checkpoint/base/__init__.py`

#### Checkpoint 结构

```python
class Checkpoint(TypedDict):
    v: int  # 版本
    id: str  # 唯一单调 ID
    ts: str  # ISO 8601 时间戳
    channel_values: dict[str, Any]  # 当前通道值
    channel_versions: dict[str, int]  # 每个通道的版本
    versions_seen: dict[str, dict]  # 每个节点看到的版本
    updated_channels: list[str] | None  # 此步骤中更新的通道
```

#### 检查点实现

**InMemorySaver:**
```python
from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)

config = {"configurable": {"thread_id": "user-123"}}
result = graph.invoke(input, config)  # 保存检查点
result = graph.invoke(input, config)  # 从检查点恢复
```

**PostgresSaver:**
```python
from langgraph.checkpoint.postgres import PostgresSaver

checkpointer = PostgresSaver.from_conn_string("postgresql://...")
graph = builder.compile(checkpointer=checkpointer)
```

**SqliteSaver:**
```python
from langgraph.checkpoint.sqlite import SqliteSaver

checkpointer = SqliteSaver.from_conn_string("sqlite:///checkpoints.db")
graph = builder.compile(checkpointer=checkpointer)
```

#### 检查点操作

```python
# 获取检查点
checkpoint_tuple = checkpointer.get(config)

# 列出检查点
for checkpoint in checkpointer.list(config, limit=10):
    print(checkpoint.checkpoint.id, checkpoint.metadata)

# 保存检查点
new_config = checkpointer.put(config, checkpoint, metadata)
```

### 4.2 人机交互与中断

**文件位置:** `types.py:446-500, 705-804`

#### Interrupt 函数

```python
from langgraph.types import interrupt, Command

def node(state: State):
    """节点可以中断执行以等待人类输入"""
    answer = interrupt("What is your age?")  # 暂停执行
    return {"age": answer}
```

#### 使用 Command 恢复

```python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
import uuid

checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)

config = {"configurable": {"thread_id": uuid.uuid4()}}

# 第一次调用 - 遇到中断
for chunk in graph.stream({"name": "Alice"}, config):
    print(chunk)  # 包含 Interrupt 对象

# 使用 Command 恢复执行
command = Command(resume="25")
for chunk in graph.stream(command, config):
    print(chunk)  # 从中断处继续
```

#### Interrupt 类

```python
@dataclass(frozen=True)
class Interrupt:
    value: Any  # 向客户端显示的值
    id: str  # 唯一中断 ID
```

#### 编译时中断配置

```python
graph = builder.compile(
    checkpointer=checkpointer,
    interrupt_before=["node_a"],  # 在 node_a 之前中断
    interrupt_after=["node_b"]    # 在 node_b 之后中断
)
```

### 4.3 子图和组合

**文件位置:** `pregel/main.py:948-987`

#### 创建子图

```python
from langgraph.graph import StateGraph, START, END

# 内部图
class InnerState(TypedDict):
    value: int

inner_builder = StateGraph(InnerState)
inner_builder.add_node("inner_node", lambda s: {"value": s["value"] * 2})
inner_builder.add_edge(START, "inner_node")
inner_builder.add_edge("inner_node", END)
inner_graph = inner_builder.compile()

# 外部图
class OuterState(TypedDict):
    value: int
    result: str

outer_builder = StateGraph(OuterState)
outer_builder.add_node("subgraph", inner_graph)
outer_builder.add_node("final", lambda s: {"result": f"Result: {s['value']}"})
outer_builder.add_edge(START, "subgraph")
outer_builder.add_edge("subgraph", "final")
outer_builder.add_edge("final", END)

graph = outer_builder.compile()
result = graph.invoke({"value": 5})
# {'value': 10, 'result': 'Result: 10'}
```

#### 子图特性

- 嵌套图执行
- 父子之间的状态映射
- 每个子图独立检查点
- 检查点继承控制

### 4.4 Send 动态路由和 Map-Reduce

**文件位置:** `types.py:574-647`

#### Send 基础用法

```python
from langgraph.types import Send
from typing import Annotated
import operator

class State(TypedDict):
    subjects: list[str]
    jokes: Annotated[list[str], operator.add]

def continue_to_jokes(state: State):
    """为每个主题创建一个 Send"""
    return [Send("generate_joke", {"subject": s}) for s in state["subjects"]]

def generate_joke(state):
    """处理单个主题"""
    return {"jokes": [f"Joke about {state['subject']}"]}

builder = StateGraph(State)
builder.add_node("generate_joke", generate_joke)
builder.add_conditional_edges(START, continue_to_jokes)
builder.add_edge("generate_joke", END)

graph = builder.compile()
result = graph.invoke({"subjects": ["cats", "dogs"]})
# {'subjects': ['cats', 'dogs'], 'jokes': ['Joke about cats', 'Joke about dogs']}
```

#### Map-Reduce 模式

```python
class MapReduceState(TypedDict):
    items: list[int]
    results: Annotated[list[int], operator.add]
    total: int

def map_items(state: MapReduceState):
    """Map: 为每个项目发送到处理节点"""
    return [Send("process", {"item": item}) for item in state["items"]]

def process(state):
    """处理单个项目"""
    return {"results": [state["item"] * 2]}

def reduce_results(state: MapReduceState):
    """Reduce: 聚合结果"""
    return {"total": sum(state["results"])}

builder = StateGraph(MapReduceState)
builder.add_node("process", process)
builder.add_node("reduce", reduce_results)
builder.add_conditional_edges(START, map_items)
builder.add_edge("process", "reduce")
builder.add_edge("reduce", END)

graph = builder.compile()
result = graph.invoke({"items": [1, 2, 3, 4, 5]})
# {'items': [1, 2, 3, 4, 5], 'results': [2, 4, 6, 8, 10], 'total': 30}
```

### 4.5 Command 高级控制流

**文件位置:** `types.py:653-699`

#### Command 结构

```python
@dataclass(frozen=True)
class Command:
    graph: str | None = None  # 目标图 (None=当前, "PARENT"=父图)
    update: dict | None = None  # 状态更新
    resume: dict | None = None  # 中断恢复值
    goto: str | list[str] | None = None  # 下一个节点
```

#### Command 用法

```python
from langgraph.types import Command

def node(state: State) -> Command:
    """使用 Command 进行高级控制"""
    return Command(
        update={"counter": state["counter"] + 1},
        goto="next_node"  # 跳转到特定节点
    )

def conditional_node(state: State) -> Command:
    """条件跳转"""
    if state["value"] > 10:
        return Command(update={"result": "high"}, goto="high_node")
    else:
        return Command(update={"result": "low"}, goto="low_node")

def parent_update_node(state: State) -> Command:
    """更新父图状态"""
    return Command(
        graph="PARENT",
        update={"parent_value": state["child_value"]}
    )
```

### 4.6 流式模式

**文件位置:** `types.py:118-132`

#### 流式模式类型

```python
# 1. values 模式 - 每步后的完整状态
for chunk in graph.stream(input, config, stream_mode="values"):
    print(chunk)  # {'count': 1, 'name': 'Alice'}

# 2. updates 模式 - 仅节点更新
for chunk in graph.stream(input, config, stream_mode="updates"):
    print(chunk)  # {'node_a': {'count': 1}}

# 3. messages 模式 - LLM 消息逐令牌
for chunk in graph.stream(input, config, stream_mode="messages"):
    print(chunk)  # AIMessageChunk(content="Hello")

# 4. custom 模式 - 来自 StreamWriter 的自定义数据
for chunk in graph.stream(input, config, stream_mode="custom"):
    print(chunk)  # 自定义数据

# 5. debug 模式 - 检查点和任务事件
for chunk in graph.stream(input, config, stream_mode="debug"):
    print(chunk)  # 调试信息

# 6. 多模式 - 组合多种模式
for chunk in graph.stream(input, config, stream_mode=["values", "updates"]):
    print(chunk)
```

#### StreamWriter 使用

```python
def node(state: State, *, writer: StreamWriter):
    """使用 StreamWriter 写入自定义流数据"""
    writer({"event": "processing", "progress": 0.5})
    # 处理逻辑
    writer({"event": "complete", "progress": 1.0})
    return {"result": "done"}

# 消费自定义流
for chunk in graph.stream(input, config, stream_mode="custom"):
    if chunk[1] == "custom":
        print(chunk[2])  # {'event': 'processing', 'progress': 0.5}
```

### 4.7 重试和缓存策略

**文件位置:** `types.py:404-439`

#### RetryPolicy

```python
from langgraph.types import RetryPolicy

retry_policy = RetryPolicy(
    initial_interval=0.5,  # 初始重试间隔（秒）
    backoff_factor=2.0,  # 退避因子
    max_interval=128.0,  # 最大重试间隔
    max_attempts=3,  # 最大尝试次数
    jitter=True,  # 添加随机抖动
    retry_on=Exception  # 重试的异常类型
)

builder.add_node("risky_node", risky_function, retry_policy=retry_policy)
```

#### CachePolicy

```python
from langgraph.types import CachePolicy

cache_policy = CachePolicy(
    key_func=lambda input: hash(frozenset(input.items())),
    ttl=3600  # 生存时间（秒）
)

builder.add_node("expensive_node", expensive_function, cache_policy=cache_policy)
```

#### 带缓存的编译

```python
from langchain_core.caches import InMemoryCache

cache = InMemoryCache()
graph = builder.compile(cache=cache)
```

### 4.8 运行时上下文和存储

**文件位置:** `runtime.py:48-94`

#### Runtime 注入

```python
from langgraph.runtime import Runtime
from langgraph.store.memory import InMemoryStore

class Context(TypedDict):
    user_id: str
    session_id: str

class State(TypedDict):
    response: str

def personalized_node(state: State, runtime: Runtime[Context]) -> State:
    """访问运行时上下文和存储"""
    user_id = runtime.context.user_id

    # 访问存储
    if runtime.store:
        memory = runtime.store.get(("users",), user_id)
        if memory:
            name = memory.value["name"]
        else:
            name = "Guest"

    # 写入自定义流
    runtime.stream_writer({"event": "greeting", "user": user_id})

    # 访问上一步状态
    if runtime.previous:
        print(f"Previous state: {runtime.previous}")

    return {"response": f"Hello {name}!"}

# 设置存储
store = InMemoryStore()
store.put(("users",), "user_123", {"name": "Alice"})

# 编译图
graph = (
    StateGraph(state_schema=State, context_schema=Context)
    .add_node("greet", personalized_node)
    .add_edge(START, "greet")
    .add_edge("greet", END)
    .compile(store=store)
)

# 调用时提供上下文
result = graph.invoke(
    {},
    context=Context(user_id="user_123", session_id="session_456")
)
# {'response': 'Hello Alice!'}
```

#### Store 操作

```python
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()

# 存储数据
store.put(("users",), "user_123", {"name": "Alice", "age": 30})
store.put(("sessions",), "session_456", {"started": "2024-01-01"})

# 检索数据
memory = store.get(("users",), "user_123")
print(memory.value)  # {'name': 'Alice', 'age': 30}

# 列出数据
for item in store.list(("users",)):
    print(item.key, item.value)

# 删除数据
store.delete(("users",), "user_123")
```

### 4.9 预构建代理

**文件位置:** `prebuilt/chat_agent_executor.py`

#### create_react_agent

```python
from langgraph.prebuilt import create_react_agent
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

@tool
def get_weather(location: str) -> str:
    """获取天气信息"""
    return f"The weather in {location} is sunny"

model = ChatOpenAI(model="gpt-4")
tools = [get_weather]

agent = create_react_agent(model, tools)

result = agent.invoke({"messages": [("user", "What's the weather in SF?")]})
print(result["messages"][-1].content)
```

#### ToolNode

```python
from langgraph.prebuilt import ToolNode

tool_node = ToolNode(tools)

# 在图中使用
builder.add_node("tools", tool_node)
```

---

## 5. 示例实现

### 5.1 简单顺序图

**文件位置:** `README.md:28-52`

```python
from langgraph.graph import START, StateGraph
from typing_extensions import TypedDict

class State(TypedDict):
    text: str

def node_a(state: State) -> dict:
    return {"text": state["text"] + "a"}

def node_b(state: State) -> dict:
    return {"text": state["text"] + "b"}

graph = StateGraph(State)
graph.add_node("node_a", node_a)
graph.add_node("node_b", node_b)
graph.add_edge(START, "node_a")
graph.add_edge("node_a", "node_b")

result = graph.compile().invoke({"text": ""})
# {'text': 'ab'}
```

### 5.2 条件路由示例

**文件位置:** `examples/chatbot-simulation-evaluation/simulation_utils.py:80-124`

```python
from typing import Annotated, Optional, Literal
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

class SimulationState(TypedDict):
    messages: Annotated[list, add_messages]
    max_turns: int

def user_node(state: SimulationState):
    """用户节点"""
    return {"messages": [("user", "Hello")]}

def assistant_node(state: SimulationState):
    """助手节点"""
    return {"messages": [("assistant", "Hi there!")]}

def should_continue(state: SimulationState) -> Literal["assistant", "end"]:
    """决定是否继续对话"""
    messages = state["messages"]
    if len(messages) > state.get("max_turns", 6):
        return "end"
    elif messages[-1].content.strip() == "FINISHED":
        return "end"
    return "assistant"

graph_builder = StateGraph(SimulationState)
graph_builder.add_node("user", user_node)
graph_builder.add_node("assistant", assistant_node)
graph_builder.add_edge("assistant", "user")
graph_builder.add_conditional_edges(
    "user",
    should_continue,
    {"assistant": "assistant", "end": END}
)
graph_builder.add_edge(START, "assistant")

graph = graph_builder.compile()
```

### 5.3 翻译反馈循环示例

```python
from typing import Annotated, Literal
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END

class TranslationState(TypedDict):
    original: str
    translation: str
    feedback: str
    is_ok: bool
    attempts: int

def translator(state: TranslationState) -> dict:
    """翻译节点"""
    # 如果有反馈，根据反馈改进翻译
    if state.get("feedback"):
        translation = f"Improved: {state['original']} (considering: {state['feedback']})"
    else:
        translation = f"Translated: {state['original']}"

    return {
        "translation": translation,
        "attempts": state.get("attempts", 0) + 1
    }

def checker(state: TranslationState) -> dict:
    """检查节点"""
    # 简单检查逻辑
    if state["attempts"] >= 3:
        return {"is_ok": True}

    if "good" in state["translation"].lower():
        return {"is_ok": True}
    else:
        return {
            "is_ok": False,
            "feedback": "Please make it more natural"
        }

def router(state: TranslationState) -> Literal["translator", "end"]:
    """路由函数"""
    if state.get("is_ok", False):
        return "end"
    return "translator"

# 构建图
builder = StateGraph(TranslationState)
builder.add_node("translator", translator)
builder.add_node("checker", checker)

builder.add_edge(START, "translator")
builder.add_edge("translator", "checker")
builder.add_conditional_edges(
    "checker",
    router,
    {"translator": "translator", "end": END}
)

graph = builder.compile()

# 执行
result = graph.invoke({"original": "Hello world"})
print(result)
```

**工作流程:**
1. **START** → **translator**: 开始翻译
2. **translator** → **checker**: 检查翻译质量
3. **checker** → **router**: 决定下一步
   - 如果 `is_ok` 为 True → **END**
   - 如果 `is_ok` 为 False → 回到 **translator**

### 5.4 Map-Reduce 示例

**文件位置:** `types.py:591-616`

```python
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.types import Send
from langgraph.graph import StateGraph, START, END
import operator

class OverallState(TypedDict):
    subjects: list[str]
    jokes: Annotated[list[str], operator.add]

def continue_to_jokes(state: OverallState):
    """Map: 为每个主题创建并行任务"""
    return [Send("generate_joke", {"subject": s}) for s in state["subjects"]]

def generate_joke(state):
    """处理单个主题"""
    subject = state.get("subject", "unknown")
    return {"jokes": [f"Why did the {subject} cross the road? To get to the other side!"]}

builder = StateGraph(OverallState)
builder.add_node("generate_joke", generate_joke)
builder.add_conditional_edges(START, continue_to_jokes)
builder.add_edge("generate_joke", END)

graph = builder.compile()

result = graph.invoke({"subjects": ["chicken", "cat", "dog"]})
print(result)
# {
#   'subjects': ['chicken', 'cat', 'dog'],
#   'jokes': [
#     'Why did the chicken cross the road? To get to the other side!',
#     'Why did the cat cross the road? To get to the other side!',
#     'Why did the dog cross the road? To get to the other side!'
#   ]
# }
```

### 5.5 人机交互示例

**文件位置:** `types.py:727-784`

```python
import uuid
from typing import Optional
from typing_extensions import TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.constants import START, END
from langgraph.graph import StateGraph
from langgraph.types import interrupt, Command

class State(TypedDict):
    name: str
    age: Optional[int]
    email: Optional[str]

def collect_name(state: State):
    """收集姓名"""
    if not state.get("name"):
        name = interrupt("What is your name?")
        return {"name": name}
    return {}

def collect_age(state: State):
    """收集年龄"""
    age = interrupt("What is your age?")
    return {"age": int(age)}

def collect_email(state: State):
    """收集邮箱"""
    email = interrupt("What is your email?")
    return {"email": email}

builder = StateGraph(State)
builder.add_node("collect_name", collect_name)
builder.add_node("collect_age", collect_age)
builder.add_node("collect_email", collect_email)

builder.add_edge(START, "collect_name")
builder.add_edge("collect_name", "collect_age")
builder.add_edge("collect_age", "collect_email")
builder.add_edge("collect_email", END)

checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)

config = {"configurable": {"thread_id": str(uuid.uuid4())}}

# 第一次调用 - 询问姓名
for chunk in graph.stream({}, config):
    print(chunk)
    # 输出包含 Interrupt(value="What is your name?", id="...")

# 恢复 - 提供姓名
for chunk in graph.stream(Command(resume="Alice"), config):
    print(chunk)
    # 输出包含 Interrupt(value="What is your age?", id="...")

# 恢复 - 提供年龄
for chunk in graph.stream(Command(resume="30"), config):
    print(chunk)
    # 输出包含 Interrupt(value="What is your email?", id="...")

# 恢复 - 提供邮箱
for chunk in graph.stream(Command(resume="alice@example.com"), config):
    print(chunk)
    # 最终状态: {'name': 'Alice', 'age': 30, 'email': 'alice@example.com'}
```

### 5.6 ReAct 代理示例

**文件位置:** `examples/react-agent-from-scratch.ipynb`

```python
from typing import Annotated, Literal
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

# 定义工具
@tool
def search(query: str) -> str:
    """搜索信息"""
    return f"Search results for: {query}"

@tool
def calculator(expression: str) -> str:
    """计算数学表达式"""
    try:
        return str(eval(expression))
    except:
        return "Error in calculation"

tools = [search, calculator]

# 定义状态
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]

# 创建模型
model = ChatOpenAI(model="gpt-4")
model_with_tools = model.bind_tools(tools)

# 定义节点
def call_model(state: AgentState):
    """调用模型"""
    response = model_with_tools.invoke(state["messages"])
    return {"messages": [response]}

# 创建工具节点
tool_node = ToolNode(tools)

# 定义路由函数
def should_continue(state: AgentState) -> Literal["tools", "end"]:
    """决定是否继续调用工具"""
    last_message = state["messages"][-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "end"

# 构建图
builder = StateGraph(AgentState)
builder.add_node("agent", call_model)
builder.add_node("tools", tool_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges(
    "agent",
    should_continue,
    {"tools": "tools", "end": END}
)
builder.add_edge("tools", "agent")

graph = builder.compile()

# 使用代理
result = graph.invoke({
    "messages": [("user", "What is 25 * 4? Then search for that number.")]
})
print(result["messages"][-1].content)
```

### 5.7 多代理协作示例

**文件位置:** `examples/multi_agent/multi-agent-collaboration.ipynb`

```python
from typing import Annotated, Literal
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

class MultiAgentState(TypedDict):
    messages: Annotated[list, add_messages]
    next_agent: str

def researcher(state: MultiAgentState):
    """研究员代理"""
    return {
        "messages": [("assistant", "Research completed: Found relevant data")],
        "next_agent": "writer"
    }

def writer(state: MultiAgentState):
    """写作代理"""
    return {
        "messages": [("assistant", "Article written based on research")],
        "next_agent": "reviewer"
    }

def reviewer(state: MultiAgentState):
    """审核代理"""
    return {
        "messages": [("assistant", "Review complete: Article approved")],
        "next_agent": "end"
    }

def router(state: MultiAgentState) -> Literal["researcher", "writer", "reviewer", "end"]:
    """路由到下一个代理"""
    next_agent = state.get("next_agent", "researcher")
    if next_agent == "end":
        return "end"
    return next_agent

builder = StateGraph(MultiAgentState)
builder.add_node("researcher", researcher)
builder.add_node("writer", writer)
builder.add_node("reviewer", reviewer)

builder.add_edge(START, "researcher")
builder.add_conditional_edges(
    "researcher",
    router,
    {"researcher": "researcher", "writer": "writer", "reviewer": "reviewer", "end": END}
)
builder.add_conditional_edges(
    "writer",
    router,
    {"researcher": "researcher", "writer": "writer", "reviewer": "reviewer", "end": END}
)
builder.add_conditional_edges(
    "reviewer",
    router,
    {"researcher": "researcher", "writer": "writer", "reviewer": "reviewer", "end": END}
)

graph = builder.compile()
result = graph.invoke({"messages": [("user", "Write an article about AI")]})
```

---

## 6. 关键文件位置总结

### 6.1 核心框架文件

| 功能 | 文件路径 | 行数 | 描述 |
|------|---------|------|------|
| **StateGraph** | `libs/langgraph/langgraph/graph/state.py` | 1752 | 状态图构建器，核心 API |
| **Pregel 引擎** | `libs/langgraph/langgraph/pregel/main.py` | 3667 | 执行引擎，实现 BSP 模型 |
| **执行循环** | `libs/langgraph/langgraph/pregel/_loop.py` | 1423 | 同步/异步执行循环 |
| **图算法** | `libs/langgraph/langgraph/pregel/_algo.py` | 1233 | 任务准备、中断、写入应用 |
| **类型定义** | `libs/langgraph/langgraph/types.py` | 872 | Send, Command, Interrupt 等 |
| **运行时** | `libs/langgraph/langgraph/runtime.py` | 150+ | Runtime 上下文注入 |
| **消息图** | `libs/langgraph/langgraph/graph/message.py` | 372 | MessageGraph, add_messages |
| **常量** | `libs/langgraph/langgraph/constants.py` | - | START, END 常量 |

### 6.2 通道系统

| 通道类型 | 文件路径 | 描述 |
|---------|---------|------|
| **BaseChannel** | `libs/langgraph/langgraph/channels/base.py` | 通道抽象基类 |
| **LastValue** | `libs/langgraph/langgraph/channels/last_value.py` | 单值通道 |
| **BinaryOperatorAggregate** | `libs/langgraph/langgraph/channels/binop.py` | 二元运算符聚合 |
| **Topic** | `libs/langgraph/langgraph/channels/topic.py` | 发布/订阅通道 |
| **EphemeralValue** | `libs/langgraph/langgraph/channels/ephemeral_value.py` | 临时值通道 |
| **NamedBarrierValue** | `libs/langgraph/langgraph/channels/named_barrier_value.py` | 屏障同步 |

### 6.3 检查点系统

| 组件 | 文件路径 | 描述 |
|------|---------|------|
| **基础接口** | `libs/checkpoint/langgraph/checkpoint/base/__init__.py` | Checkpoint, BaseCheckpointSaver |
| **内存实现** | `libs/checkpoint/langgraph/checkpoint/memory/__init__.py` | InMemorySaver |
| **PostgreSQL** | `libs/checkpoint-postgres/langgraph/checkpoint/postgres/` | PostgresSaver |
| **SQLite** | `libs/checkpoint-sqlite/langgraph/checkpoint/sqlite/` | SqliteSaver |

### 6.4 Pregel 组件

| 组件 | 文件路径 | 描述 |
|------|---------|------|
| **通道读取** | `libs/langgraph/langgraph/pregel/_read.py` | ChannelRead, PregelNode |
| **通道写入** | `libs/langgraph/langgraph/pregel/_write.py` | ChannelWrite |
| **检查点管理** | `libs/langgraph/langgraph/pregel/_checkpoint.py` | 检查点创建/恢复 |
| **任务执行** | `libs/langgraph/langgraph/pregel/_runner.py` | PregelRunner |
| **协议** | `libs/langgraph/langgraph/pregel/protocol.py` | PregelProtocol |

### 6.5 预构建组件

| 组件 | 文件路径 | 描述 |
|------|---------|------|
| **ReAct 代理** | `libs/prebuilt/langgraph/prebuilt/chat_agent_executor.py` | create_react_agent |
| **工具节点** | `libs/prebuilt/langgraph/prebuilt/tool_node.py` | ToolNode |

### 6.6 示例文件

| 示例 | 文件路径 | 描述 |
|------|---------|------|
| **ReAct 代理** | `examples/react-agent-from-scratch.ipynb` | 从头构建 ReAct 代理 |
| **多代理协作** | `examples/multi_agent/multi-agent-collaboration.ipynb` | 多代理系统 |
| **层级代理团队** | `examples/multi_agent/hierarchical_agent_teams.ipynb` | 层级代理架构 |
| **人机交互** | `examples/human_in_the_loop/wait-user-input.ipynb` | 等待用户输入 |
| **子图** | `examples/subgraph.ipynb` | 子图组合 |
| **工具调用** | `examples/tool-calling.ipynb` | 工具调用模式 |
| **RAG** | `examples/rag/langgraph_agentic_rag.ipynb` | 代理式 RAG |
| **反思** | `examples/reflection/reflection.ipynb` | 反思模式 |
| **计划执行** | `examples/plan-and-execute/plan-and-execute.ipynb` | 计划和执行模式 |

### 6.7 关键代码位置速查

#### 节点添加
- **文件:** `graph/state.py`
- **行数:** 788-840
- **方法:** `add_node(key, action, retry_policy, cache_policy)`

#### 边添加
- **文件:** `graph/state.py`
- **行数:** 788-840
- **方法:** `add_edge(start, end)`

#### 条件边添加
- **文件:** `graph/state.py`
- **行数:** 788-840
- **方法:** `add_conditional_edges(source, path, path_map)`

#### 图编译
- **文件:** `graph/state.py`
- **行数:** 1038-1193
- **方法:** `compile(checkpointer, interrupt_before, interrupt_after)`

#### Send 动态路由
- **文件:** `types.py`
- **行数:** 574-647
- **类:** `Send(node, arg)`

#### Command 控制流
- **文件:** `types.py`
- **行数:** 653-699
- **类:** `Command(graph, update, resume, goto)`

#### Interrupt 中断
- **文件:** `types.py`
- **行数:** 446-500, 705-804
- **函数:** `interrupt(value)`

#### 通道创建
- **文件:** `graph/state.py`
- **行数:** 260-290
- **函数:** `_add_schema(schema)`

#### 执行循环
- **文件:** `pregel/_loop.py`
- **行数:** 50-700 (同步), 750-1423 (异步)
- **类:** `PregelLoop`, `AsyncPregelLoop`

#### 任务准备
- **文件:** `pregel/_algo.py`
- **行数:** 200-450
- **函数:** `prepare_next_tasks()`

#### 中断检查
- **文件:** `pregel/_algo.py`
- **行数:** 100-150
- **函数:** `should_interrupt()`

---

## 7. 框架设计模式总结

### 7.1 核心设计模式

#### Bulk Synchronous Parallel (BSP) 模型
LangGraph 使用 Pregel 的 BSP 模型：
1. **超步 (Superstep)**: 所有节点并行执行
2. **屏障同步**: 等待所有节点完成
3. **消息传递**: 通过通道传递状态更新
4. **迭代**: 重复直到达到终止条件

#### 通道模式
- **LastValue**: 单写入者模式
- **BinaryOperatorAggregate**: 多写入者聚合模式
- **Topic**: 发布/订阅模式
- **EphemeralValue**: 临时状态模式

#### 检查点模式
- **时间旅行**: 回到任何历史状态
- **分支**: 从检查点创建新分支
- **恢复**: 从失败中恢复

### 7.2 常见使用模式

#### 1. 顺序执行
```
START → Node A → Node B → Node C → END
```

#### 2. 条件分支
```
START → Node A → Router → Node B (条件 1)
                       → Node C (条件 2)
```

#### 3. 循环
```
START → Node A → Checker → Node A (未完成)
                        → END (完成)
```

#### 4. 并行执行
```
START → [Node A, Node B, Node C] → Aggregator → END
```

#### 5. Map-Reduce
```
START → Mapper → [Process 1, Process 2, ...] → Reducer → END
```

#### 6. 人机交互
```
START → Node A → Interrupt → (等待输入) → Node B → END
```

#### 7. 多代理协作
```
START → Agent 1 → Agent 2 → Agent 3 → END
```

---

## 8. 最佳实践

### 8.1 状态设计
- 使用 TypedDict 定义清晰的状态模式
- 为需要聚合的字段使用 Annotated 和归约器
- 保持状态扁平化，避免深层嵌套
- 使用有意义的键名

### 8.2 节点设计
- 每个节点应该有单一职责
- 节点应该是纯函数（无副作用）
- 返回部分状态更新，不是完整状态
- 使用类型提示提高可读性

### 8.3 图结构
- 保持图结构简单明了
- 使用有意义的节点名称
- 避免过深的嵌套
- 合理使用子图进行模块化

### 8.4 错误处理
- 使用 RetryPolicy 处理临时错误
- 在节点中捕获和处理预期错误
- 使用检查点从失败中恢复
- 记录错误信息到状态

### 8.5 性能优化
- 使用 CachePolicy 缓存昂贵操作
- 并行执行独立节点
- 使用 Send 实现动态并行
- 选择合适的检查点实现

### 8.6 调试
- 使用 debug=True 编译图
- 使用 stream_mode="debug" 查看详细执行
- 检查检查点历史
- 使用 LangSmith 进行跟踪

---

## 9. 总结

LangGraph 是一个强大的框架，用于构建有状态的多代理应用程序。其核心特性包括：

1. **状态管理**: 通过通道系统管理复杂状态
2. **图执行**: 基于 Pregel 的 BSP 模型
3. **检查点**: 持久化和时间旅行
4. **人机交互**: 中断和恢复机制
5. **动态路由**: Send 和 Command 控制流
6. **可组合性**: 子图和模块化设计
7. **流式执行**: 多种流式模式
8. **容错性**: 重试和缓存策略

通过理解这些核心概念和文件结构，您可以构建复杂的代理系统，从简单的顺序工作流到复杂的多代理协作系统。
```

