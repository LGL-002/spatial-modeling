# 项目代码 · 学习地图

> 面向完全零基础读者。这里的代码全部由 AI 生成，本目录的作用是**把代码拆开讲清楚**：
> 每个概念对应哪一行、为什么这么写、怎么验证自己真的看懂了。
> 代码本身已带中文注释，本目录是在注释之上再讲一遍"原理与套路"。
> 全目录分两条学习线：**01—06 深度学习线**（N4，模型怎么训练推理）、
> **07—09 样本工程线**（N2，训练数据怎么来、标签怎么保证可信）。

---

## 一、怎么用这套文档

1. **同一条线内按顺序读**，每篇控制在 5~10 分钟。两条线之间没有强依赖，可按任务节点选读。
2. 每篇都有「**对应代码**」链接，点开对照着看。
3. 每篇末尾有「**动手练习**」和「**命令**」。把命令跑一遍，看到预期输出才算学过。
4. 卡住时不要跳篇：03 讲 CNN，05 讲训练，中间缺一环后面就看不懂；07 讲采样骨架，
   08 的 JM 与 09 的标注流程都建立在它之上。

**统一自测命令**（在项目根目录、`spatial-modeling` 环境里执行）。两条通道都要会：冒烟块保证"能跑"，pytest 保证"结果对"：

```powershell
# ① 冒烟块：纯断言、无输出，退出码 0 即通过
# 深度学习线（N4）
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.data_patch
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.models.cnn
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.models.transformer
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.train
E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer
# 样本工程线（N2）
E:\MiniForge\envs\spatial-modeling\python.exe -m src.sample.sampling
E:\MiniForge\envs\spatial-modeling\python.exe -m src.sample.jm

# ② 正式用例：正常值 + 边界 + 异常，逐个用例可见
E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests -v
# 只跑样本工程线三件套
E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests/test_sampling.py tests/test_jm.py tests/test_n2_finalize.py -v
```

> 规范：`src/` 内不用 `print` 打印中间结果验证，验证一律用 `assert`；核心函数必须在 `tests/test_{模块名}.py` 有对应用例。

---

## 二、九篇学习内容（两条学习线）

### 深度学习线（N4）

| 篇 | 类别 | 回答的问题 | 对应文件 | 难度 |
|---|---|---|---|---|
| [01](01-python-basics.md) | **Python 语言基本功** | 这些 `def`、`->`、`assert`、`__main__` 是什么写法套路 | 全部 `.py` | ⭐ |
| [02](02-numpy-tensor.md) | **NumPy 数组与张量** | `(14, 9, 9)` 到底怎么读？邻域块是怎么切出来的 | `data_patch.py` | ⭐⭐ |
| [03](03-pytorch-cnn.md) | **PyTorch 机制 + 卷积网络** | 卷积、池化、全连接是什么？`nn.Module` 怎么组织 | `models/cnn.py` | ⭐⭐⭐ |
| [04](04-transformer-attention.md) | **Transformer 与自注意力** | 不用卷积的网络怎么"看"图？token 是什么 | `models/transformer.py` | ⭐⭐⭐⭐ |
| [05](05-training-earlystop.md) | **训练 / 验证 / 早停** | 模型怎么"学"？为什么要验证集和早停 | `train.py` | ⭐⭐⭐ |
| [06](06-inference-mosaic.md) | **推理与拼接** | 一块块预测完，怎么拼回整张图并和坐标系对齐 | `infer.py` | ⭐⭐⭐ |

### 样本工程线（N2）

| 篇 | 类别 | 回答的问题 | 对应文件 | 难度 |
|---|---|---|---|---|
| [07](07-rs-sampling-basics.md) | **遥感采样工程** | 掩膜、随机抽样、仿射坐标、最小间距怎么把栅格变成点 | `src/sample/sampling.py`、`n2_generate_candidates.py` | ⭐⭐ |
| [08](08-jm-separability.md) | **JM 可分离性检验** | 训练前怎么量化"类与类好不好分"？Bhattacharyya 距离公式怎么落地 | `src/sample/jm.py`、`n2_jm_test.py` | ⭐⭐⭐ |
| [09](09-labeling-ai-assist.md) | **标注工作流与 AI 辅助边界** | 预标签/目视/AI 补标各干什么？人机边界、留痕与回滚怎么保证标签可信 | `n2_gee_prelabel.py`、`n2_auto_*.py`、`n2_rebalance.py`、`n2_finalize.py` | ⭐⭐⭐ |

### 分类逻辑

- **01 语言层**：与深度学习无关，纯粹是读 Python 代码的门槛（两条线通用）。
- **02 数据层**：深度学习的一切输入都是"多维数组"，先会读 shape。
- **03~04 模型层**：两种网络结构，CNN 管局部，Transformer 管全局。
- **05 流程层**：模型有了，得让它学（训练）并防过拟合（早停）。
- **06 落地层**：把模型变成一张能和行政边界叠合的栅格图。
- **07 采样层**：模型的输入从哪来——从特征堆栈产生位置合规、间距合规、可复现的候选点。
- **08 检验层**：在训练之前用统计指标证明样本类间可分，问题提前暴露而不是事后解释。
- **09 标注层**：标签质量是全链路真值，核心是"人工锚点为真值、AI 只做可留痕可回滚的辅助"。

---

## 三、术语速查（读文档时随时回来看）

### 深度学习线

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

### 样本工程线

| 术语 | 一句话解释 |
|---|---|
| 共掩膜 (Mask) | 14 波段任一为 -9999/NaN 即整像元无效的布尔数组 `(H,W)`，采样只在 True 处进行 |
| nodata | 无效像元标记值，本项目锁定 -9999 |
| 仿射变换 (Affine) | 行列号与投影坐标（米）的换算式，像元中心要行列各加 0.5 |
| EPSG:32648 | WGS 84 / UTM 48N 投影坐标系，全项目几何数据统一使用 |
| 空间自相关 | 相邻像元特征近似；点间距太近会让验证精度虚高，故约束 ≥2 像元 |
| 分层抽样 | 按类别配额分别抽样，保证水域等少数类也能凑够每类 120 |
| 7:3 划分 | 每类独立按 train 84 / valid 36 划分，`stratify=class_code, random_state=42` |
| NDVI / NDBI / MNDWI | 植被指数 / 建成区指数 / 改进水体指数，由反射率波段组合算出 |
| WorldCover | ESA 的 10 m 全球土地覆盖产品；v200 为 2021 期，1992 期只能作空间引导 |
| Bhattacharyya 距离 B | 衡量两个分布重叠度，含均值差二次型与协方差形状两项 |
| JM 距离 | `√(2(1−e^(−B)))`，值域 `[0, √2≈1.414]`，越大越可分；本项目只报告不判定 |
| 典型箱 | 人工锚点各特征 p10—p90 构成的联合判据，4/4 命中才补标城镇 |
| 标准化距离 | `(x−μ)/σ` 后算 RMS 欧氏距离，消除量纲，配平/裁剪按它排序 |
| 留痕 / 可回滚 | AI 自动点在 note 打 `AI_auto_*` 标记，写回前备份，可整批撤销 |
| dry-run / apply | 只统计不写文件的预审模式 / 确认后才写回的执行模式，两者互斥 |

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
| `--dry-run` / `--apply` | N2 脚本的互斥参数：先预审、确认后写回，写回前自动备份 |
| `AI_auto_*`（note 列） | 该标签由 AI 辅助产生、非人工判读，可按标记整批撤销 |
| `需人工核对` | GEE 数据集 ID、波段名、投影等外部标识，使用前必须人工核验 |

---

## 五、学完之后你应该能回答

### 深度学习线

1. 为什么输入 shape 是 `(14, 9, 9)` 而不是 `(9, 9, 14)`？
2. 9×9 经过两层 2×2 池化，特征图变成几乘几？为什么全连接层写死 `64*2*2`？
3. 模型输出 4 个数，怎样变成 1/2/3/4 的类别编码？
4. 训练里那五行 `zero_grad → forward → loss → backward → step` 各干什么？
5. 早停的 `patience=3` 意味着什么？
6. 拼接时为什么 `stride` 小于 `patch_size` 就会有重叠？重叠区谁覆盖谁？

### 样本工程线

7. 共掩膜为什么沿 `axis=0` 用 `any`？一个波段 nodata 与全波段 nodata 的处理有区别吗？
8. 已知 `Affine(30,0,500000,0,-30,4100000)`，第 5 行第 8 列像元中心的投影坐标是多少？
9. 最小间距约束防的是什么统计问题？为什么 1992 期是 60 m、2021 期是 30 m？
10. JM 的两项（均值差二次型、协方差形状项）各衡量什么？为什么要 ridge 1e-6 和 `slogdet`？
11. 1992 期为什么不能直接采信 WorldCover 标签？MNDWI 水域先验解决什么问题？
12. 用哪四个机制回答"AI 有没有替你做标注决策"？自动点出错时怎么整批回滚？

答不上来就回到对应篇章，别急着往后看。
