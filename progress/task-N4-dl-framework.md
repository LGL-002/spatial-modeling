# 任务清单 · N4 深度学习框架预研

> 任务编号：N4-dl-framework
> 指导文件：`progress/guidance/N4-dl-framework-guidance.md`
> 创建日期：2026-11-05
> 状态：🟡 执行中

---

## 步骤打勾清单

### A. 输入规范设计（B-DL-01）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| A1 | 确定邻域块大小（**9×9**，约定 r5 §4.3 允许 7×7 或 9×9）、波段顺序（r5 14 维锁定）、归一化（Min-Max → [0,1]） | ✅ | 取 9×9：区间上限，上下文更足且两次池化后为 2×2；代码原为 15×15，已按约定 r5 改齐 |
| A2 | 写出 `src/dl/input_spec.md` | ✅ | 含波段顺序表、归一化公式、两期一致规则、ViT 切片约定 |
| A3 | 在 `constants.py` 定义 PATCH_SIZE、BAND_ORDER、N_CLASSES=4、CLASS_MAP | ✅ | 常量模块 + `__init__.py` 导出 |

### B. 邻域块导出骨架（B-DL-02）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| B1 | 实现 `extract_patch`，中心/边界两种情形断言 shape (14,9,9) | ✅ | self-test 全部通过（边界补 0：448/784 个） |
| B2 | 预留真实数据源接口 `load_feature_stack(period)` + TODO | ✅ | 路径与字段按 r5 约定 |

### C. CNN 网络骨架（B-DL-03）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| C1 | 实现 `SimpleCNN`，假张量 (2,14,9,9) → (2,4) | ✅ | self-test 通过，参数量 39,268 |
| C2 | 记录参数量，写进模型卡模板 | ✅ | model_card.md 留占位，训练后填 |

### D. 轻量 Transformer 骨架（B-DL-04）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| D1 | 实现 `TinyViT`，假张量 (2,14,9,9) → (2,4) | ✅ | self-test 通过，参数量 143,108 |
| D2 | 注释标明"结构以实际训练为准" | ✅ | 代码中有注释；编码器 4 层（约定 4—6 层） |

### E. 训练/验证/早停骨架（B-DL-05）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| E1 | 假数据跑 3~5 epoch，损失可算、梯度可回传、早停可触发 | ✅ | SimpleCNN + FakePatchDataset 验证 |
| E2 | 固定 random_state=42 | ✅ | 全局常量 |

### F. 推理与拼接骨架（B-DL-06）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| F1 | 假全图 sliding_infer，输出 shape 与输入空间尺寸一致 | ✅ | 60×80 假图测试通过 |
| F2 | 预留 EPSG:32648 对齐 + 边界裁剪接口（TODO） | ✅ | align_to_reference() 函数预留 |

### G. 模型卡与日志骨架（B-DL-07）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| G1 | 建 `model_card.md` 模板 | ✅ | 含结构/参数量/超参/精度占位 |
| G2 | 约定日志路径 `log/{model_name}/` | ✅ | model_card.md 中写明 |

### H. 进度归档

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| H1 | 生成本文件 `progress/task-N4-dl-framework.md` | ✅ | |
| H2 | 在 `progress/history.md` 追加本任务记录 | 🔲 | 验收通过后追加 |

### I. 运行验证

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| I1 | data_patch.py self-test | ✅ | 中心+边界+批量全部通过 |
| I2 | models/cnn.py self-test | ✅ | forward (2,14,9,9) → (2,4)，参数量 39,268 |
| I3 | models/transformer.py self-test | ✅ | forward (2,14,9,9) → (2,4)，参数量 143,108 |
| I4 | train.py self-test | ✅ | 损失可算、梯度可回传、早停触发 |
| I5 | infer.py self-test | ✅ | 拼接形状一致 |

---

## 验收标准对照

### 必须满足项

| 编号 | 标准 | 状态 | 说明 |
|---|---|---|---|
| F-1 | input_spec.md 明确邻域块/波段顺序/归一化/两期一致 | ✅ | 9×9 / r5 14 维 / Min-Max |
| F-2 | extract_patch 对中心/边界输出 (14, PATCH, PATCH) | ✅ | self-test 断言通过 |
| F-3 | SimpleCNN 与 TinyViT 假数据 forward 输出 (B, 4) | ✅ | 各自 self-test 通过 |
| F-4 | train.py 假数据跑通：损失可算、梯度可回传、早停触发 | ✅ | FakePatchDataset 验证 |
| F-5 | infer.py 假全图 sliding_infer 输出 shape 与输入一致 | ✅ | 60×80 假图验证 |
| F-6 | 全部文件在 src/dl/，变量/文件名 ASCII | ✅ | 无中文要素词 |
| F-7 | 未依赖 A 的真实数据，接口用 TODO 预留 | ✅ | 全假数据跑通 |

### 力争达到项

| 编号 | 标准 | 状态 | 说明 |
|---|---|---|---|
| G-1 | DL 框架选型确认（PyTorch）；requirements.txt 走 uv compile | 🟡 | 已确认 PyTorch；torch 2.13.0+cu126 已拷入 spatial-modeling 环境；**用户决定暂不改 requirements.in**（保持现状） |
| G-2 | 模型卡模板填好结构/参数量示例 | ✅ | model_card.md 含结构表 |
| G-3 | 预留的 A 数据接口与 EPSG 对齐有注释 | ✅ | TODO + r5 路径 |

---

## 待办

- [ ] 把 torch 加到 requirements.in，走 uv pip compile / uv pip sync
- [ ] 待 A 交付特征堆栈与样本集后，替换 data_patch.py 的假数据源
- [ ] 真实数据训练后补全 model_card.md 精度结果
- [ ] 追加 history.md 记录
