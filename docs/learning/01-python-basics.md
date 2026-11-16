# 01 · Python 语言基本功（读代码的第一道门槛）

> 本篇不涉及深度学习，只讲"这些代码为什么长这样"。
> 你会看到 `def f(x: int = 3) -> int`、`assert`、`if __name__ == "__main__"` 等，都是同一套写法套路。

---

## 1. 模块与包：`from src.dl.constants import ...`

**对应代码**：[__init__.py#L7-L28](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/__init__.py#L7-L28)（统一导出）、[constants.py#L11-L46](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/constants.py#L11-L46)（全部常量）

Python 里一个 `.py` 文件就是一个**模块**，一个带 `__init__.py` 的文件夹就是一个**包**。

```
src/
  dl/                  ← 包
    __init__.py        ← 包的"门面"，写了它才能 import src.dl
    constants.py       ← 模块，里面全是常量
    models/            ← 子包
      __init__.py
      cnn.py
```

`constants.py` 里定义 `PATCH_SIZE = 15` 之后，别的文件这样用它：

```python
from src.dl.constants import PATCH_SIZE   # 只拿一个
```

而 `__init__.py` 里的 `__all__ = [...]` 是"对外声明我能提供这些名字"。作用很实际：**常量只写在一个文件里**，改一处，全项目生效。这就是为什么 15、14、4 这些数字不出现在各处的硬编码中。

> 记忆点：`__init__.py` = 门牌号，`__all__` = 门牌上挂的牌子。

---

## 2. 类型标注：`def f(x: int = 3) -> int`

**对应代码**：[data_patch.py#L24-L41](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L24-L41)（`make_fake_feature_stack` 的函数签名）

```python
def make_fake_feature_stack(height: int = 200, width: int = 200,
                            n_channels: int = N_CHANNELS,
                            seed: int = RANDOM_STATE) -> np.ndarray:
```

拆开看四个部分：

| 部分                        | 含义                                                            |
| --------------------------- | --------------------------------------------------------------- |
| `make_fake_feature_stack` | 函数名（动词开头，说明"干什么"）                                |
| `height: int = 200`       | 参数 height，类型提示是整数，**默认值 200**（不传就用它） |
| `-> np.ndarray`           | 返回值类型提示：返回一个 NumPy 数组                             |
| `:` 结尾 + 缩进块         | 函数体                                                          |

**关键认识：类型标注不会强制检查**，写错类型 Python 也照跑，它的价值是：

- 给读代码的人（和你）看清"这里要的是整数还是字符串"；
- 编辑器会据此给提示；
- AI 生成代码时靠它保证接口一致。

`from __future__ import annotations` 出现在每个文件开头，作用是让类型标注"延迟求值"，避免前后引用顺序问题。你不需要深究，知道它是**样板行**就行。

---

## 3. 默认参数与关键字调用

```python
extract_patch(stack, cy, cx)                 # 用默认 size=PATCH_SIZE(15)
extract_patch(stack, cy, cx, size=21)        # 显式指定 21
```

**踩过的坑**：`make_fake_feature_stack(h=200)` 会报 `TypeError: unexpected keyword argument 'h'` —— 参数名是 `height`，不是 `h`。关键字参数必须**一字不差**。这也是我之前修 self-test 的原因。

---

## 4. `assert`：跑不通就立刻停

**对应代码**：[data_patch.py#L223](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L223)（自测块里的断言）

```python
assert stack.shape == (N_CHANNELS, 200, 200), "假数据 shape 不对"
```

意思是：如果不等于这个形状，就抛 `AssertionError`，后面的代码不再执行。

深度学习代码里 `assert` 是**最便宜的调试手段**——形状错了立刻报错，比在训练里跑 20 分钟才发现维度对不上划算得多。本项目每个 `__main__` 自测块都靠它保证"输出符合预期"。

---

## 5. `raise`：明确告诉调用者"这里还没做/这里不能用"

**对应代码**：[data_patch.py#L130-L167](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L130-L167)（`load_feature_stack` 里的 `ValueError` 与 `NotImplementedError`）

```python
raise ValueError(f"period must be '1992' or '2021', got '{period}'")
raise NotImplementedError("真实数据加载待 A 交付后实现")
```

两种异常的区别：

| 异常                    | 什么时候用                                             |
| ----------------------- | ------------------------------------------------------ |
| `ValueError`          | 调用者传了非法值（比如 period 写成 `"1990"`）        |
| `NotImplementedError` | 功能还没写，**故意**占位。真实数据一行注释待启用 |

这就是"预留接口"的实现方式：函数签名先立起来、调用方代码不用改，等 A 交付数据后再补几行。

---

## 6. `if __name__ == "__main__":`：文件既能被 import，也能单独运行

**对应代码**：[cnn.py#L77-L96](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L77-L96)（`__main__` 自测块）

```python
if __name__ == "__main__":
    model = SimpleCNN()
    x = torch.randn(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    out = model(x)
    assert out.shape == (2, N_CLASSES)
```

机制：`__name__` 在"直接运行该文件"时等于 `"__main__"`，在"被别人 import"时等于模块名。所以：

- `python -m src.dl.models.cnn` → 走冒烟块，全部断言通过就以退出码 0 结束（不打印中间结果）；
- 别人 `from src.dl.models.cnn import SimpleCNN` → 冒烟块**不执行**，只拿到类。

**本项目的测试策略（两层）**：`src/` 里每个模块留一个纯断言的冒烟块（保证"能跑"），正式验证写在 `tests/test_{模块名}.py`，用 pytest 跑（覆盖正常值、边界、异常）。冒烟块通过 ≠ 用例全过，交接前两条都要跑。

---

## 7. f-string：`f"...{变量}..."`

```python
print(f"输入 shape:  {x.shape}")
print(f"模型参数量: {n_params:,}")     # :, 千分位 → 39,268
print(f"Epoch {epoch:3d}/{epochs}")    # :3d 占 3 字符宽，右对齐
```

大括号里可以是表达式，`{:格式}` 是格式化。日志能看到对齐漂亮的表格，靠的就是这个。

---

## 8. `pathlib`：路径不要用字符串拼

**对应代码**：[data_patch.py#L148-L152](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L148-L152)

```python
path_map = {
    "1992": Path("data/feature/1992_featureStack_v1_A.tif"),
    "2021": Path("data/feature/2021_featureStack_v1_A.tif"),
}
if not tif_path.exists():
    ...
```

`Path` 对象支持 `.exists()`、`.parent`、`/` 拼接。项目规范（AGENTS.md §三.3）要求：**一律 `pathlib` + 相对项目根**，禁止 `E:\` 这种绝对路径，这样换台机器也能跑。

---

## 9. 常见的循环/推导写法

```python
# enumerate：同时要序号和值
for i, dy in enumerate(range(-half, half + 1)):

# zip：两个序列成对遍历（infer.py 里把坐标和预测配对）
for (cy, cx), pred in zip(corners, preds):

# 列表推导：一行生成列表
patches = [extract_patch(stack, cy, cx, size) for cy, cx in corners]

# 字典 + 条件取值
class_code = pred + 1
```

---

## 10. `from __future__ import annotations` 与 `Optional`

**对应代码**：[train.py#L9](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L9)（typing 导入）、[train.py#L169](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L169)（`device` 参数声明）

```python
from typing import Tuple, List, Optional
device: Optional[torch.device] = None   # 可能是 torch.device，也可能是 None
```

`Optional[X]` 就是 `X 或 None`。看到它就知道"这个参数可以不传"。

---

## 动手练习

1. 打开 [constants.py#L13](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/constants.py#L13)，把 `PATCH_SIZE` 临时改成 11，再跑 `pytest tests/test_data_patch.py -v`。观察哪些用例仍然通过、哪些（比如"补 0 个数 32 / 56"）失败——这说明常量与用例是联动的，改常量必须同步改用例。**改完改回 9**。
2. 在 `python` 交互里执行：

```python
from src.dl.data_patch import make_fake_feature_stack
s = make_fake_feature_stack(height=10, width=10)
print(s.shape)      # 预期 (14, 10, 10)
print(s.mean())     # 预期约 0.5（[0,1)均匀随机）
```

3. 故意调错参数名，看报错长什么样：

```python
make_fake_feature_stack(h=10)   # TypeError，理解"关键字参数必须同名"
```

4. 回答：如果删掉 `models/__init__.py`，`from src.dl.models.cnn import SimpleCNN` 还能用吗？（提示：Python 3 有命名空间包机制，但仍建议保留 `__init__.py`，因为本项目在它里面做了统一导出。）
