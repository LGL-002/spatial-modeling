# 深度学习框架代码 · 学习地图

> 面向完全零基础读者。这里的代码全部由 AI 生成，本目录的作用是**把代码拆开讲清楚**：
> 每个概念对应哪一行、为什么这么写、怎么验证自己真的看懂了。
> 代码本身已带中文注释，本目录是在注释之上再讲一遍"原理与套路"。

---

## 一、怎么用这套文档

1. **按顺序读**（01 → 06），每篇控制在 5~10 分钟。
2. 每篇都有「**对应代码**」链接，点开对照着看。
3. 每篇末尾有「**动手练习**」和「**命令**」。把命令跑一遍，看到输出才算学过。
4. 卡住时不要跳篇：03 讲 CNN，05 讲训练，中间缺一环后面就看不懂。

**统一自测命令**（在项目根目录、`spatial-modeling` 环境里执行）。两条通道都要会：冒烟块保证"能跑"，pytest 保证"结果对"：

```powershell
# ① 冒烟块：纯断言、无输出，退出码 0 即通过
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.data_patch
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.models.cnn
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.models.transformer
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.train
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer

# ② 正式用例：正常值 + 边界 + 异常，逐个用例可见
E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests -v
```

> 规范：`src/` 内不用 `print` 打印中间结果验证，验证一律用 `assert`；核心函数必须在 `tests/test_{模块名}.py` 有对应用例。

---

## 二、六类学习内容

| 篇 | 类别 | 回答的问题 | 对应文件 | 难度 |
|---|---|---|---|---|
| [01](01-python-basics.md) | **Python 语言基本功** | 这些 `def`、`->`、`assert`、`__main__` 是什么写法套路 | 全部 `.py` | ⭐ |
| [02](02-numpy-tensor.md) | **NumPy 数组与张量** | `(14, 9, 9)` 到底怎么读？邻域块是怎么切出来的 | `data_patch.py` | ⭐⭐ |
| [03](03-pytorch-cnn.md) | **PyTorch 机制 + 卷积网络** | 卷积、池化、全连接是什么？`nn.Module` 怎么组织 | `models/cnn.py` | ⭐⭐⭐ |
| [04](04-transformer-attention.md) | **Transformer 与自注意力** | 不用卷积的网络怎么"看"图？token 是什么 | `models/transformer.py` | ⭐⭐⭐⭐ |
| [05](05-training-earlystop.md) | **训练 / 验证 / 早停** | 模型怎么"学"？为什么要验证集和早停 | `train.py` | ⭐⭐⭐ |
| [06](06-inference-mosaic.md) | **推理与拼接** | 一块块预测完，怎么拼回整张图并和坐标系对齐 | `infer.py` | ⭐⭐⭐ |

### 分类逻辑

- **01 语言层**：与深度学习无关，纯粹是读 Python 代码的门槛。
- **02 数据层**：深度学习的一切输入都是"多维数组"，先会读 shape。
- **03~04 模型层**：两种网络结构，CNN 管局部，Transformer 管全局。
- **05 流程层**：模型有了，得让它学（训练）并防过拟合（早停）。
- **06 落地层**：把模型变成一张能和行政边界叠合的栅格图。

---

## 三、术语速查（读文档时随时回来看）

| 术语 | 一句话解释 |
|---|---|
| 张量 (Tensor) | 多维数组。本项目最常见三维 `(通道, 高, 宽)`，加批次变四维 `(B, C, H, W)` |
| 通道 (Channel) | 一个"图层"。本项目 14 个通道 = 6 反射率 + 4 指数 + 4 纹理 |
| 邻域块 (Patch) | 以样本点为中心切出的 9×9 小块（约定 r5），CNN/Transformer 的输入 |
| 卷积 (Convolution) | 用小窗口在图上滑动做加权求和，提取边缘、纹理等局部特征 |
| 池化 (Pooling) | 缩小尺寸、保留主要信息，减少计算量 |
| 自注意力 (Self-Attention) | 块内每个位置都能直接和所有其他位置比较、加权 |
| token | Transformer 的输入单元，本项目把 3×3 的小块变成一个 token |
| logits | 模型输出的原始分数（未归一化），取最大者即为预测类别 |
| 损失 (Loss) | 预测与真实标签差多少，越小越好 |
| 梯度 (Gradient) | 损失对参数的变化率，指明该怎么调参数才能降损失 |
| epoch | 把训练集完整看一遍叫一轮 |
| 早停 (Early Stopping) | 验证损失连续几轮不降就停止，防止过拟合 |
| 过拟合 (Overfitting) | 训练集背得很熟、新数据却很差 |
| 推理 (Inference) | 用训练好的模型对新数据做预测 |
| 拼接 (Mosaic) | 把一块块的预测结果拼回整幅图 |
| OA / Kappa | 总体精度 / 扣除随机一致后的精度，本项目达标线 OA>75% & Kappa>0.70 |

---

## 四、代码里的注释约定

读代码时看到这些标记代表：

| 标记 | 含义 |
|---|---|
| `Args:` / `Returns:` | 参数与返回值说明（AI 生成代码的统一格式） |
| `TODO:` | 预留给真实数据的接口，现在还没实现 |
| `noqa: F401` | 提醒"这个 import 暂时没用到"，是预留给未来逻辑的 |
| `============` 分隔线 | 文件内部分区：假数据 / 核心函数 / 真实接口 / 自测 |
| `if __name__ == "__main__":` | 直接运行本文件时的自测入口 |

---

## 五、学完之后你应该能回答

1. 为什么输入 shape 是 `(14, 9, 9)` 而不是 `(9, 9, 14)`？
2. 9×9 经过两层 2×2 池化，特征图变成几乘几？为什么全连接层写死 `64*2*2`？
3. 模型输出 4 个数，怎样变成 1/2/3/4 的类别编码？
4. 训练里那五行 `zero_grad → forward → loss → backward → step` 各干什么？
5. 早停的 `patience=3` 意味着什么？
6. 拼接时为什么 `stride` 小于 `patch_size` 就会有重叠？重叠区谁覆盖谁？

答不上来就回到对应篇章，别急着往后看。
