# P064 KernelScope 复审（T013 修复轮 + ADR-009）

审查对象：HEAD `8df0af8`（463 tests）。对照 `review/independent_review.md`
（HEAD `24e21db`，FAIL：P0 G-K2、P1-1 ADR 超范围、P1-2 fixture 校准、
P1-3 假设门绕过、P2×10）、`ADR.md` ADR-008/009、
`reports/T011_gate_summary.md`、`SPEC_FREEZE.md`。只读审查 + 独立探针
（仓库 `.venv`，`TMPDIR=~/workspace/p064-establishment/tmp`），仅写本文件。

## REVIEW_VERDICT: PASS-WITH-FIXES

代码层修复全部关闭（P1-3、P2-1..6/9/10 实测复现已修复，q=1 惩罚恢复，
病态构造测试真实触发）；仅剩 3 条新 P3（见 §5）。但**项目门禁总体仍
FAIL**：G-K2 3/12 超限（max 6.24%）如实报告、未掩盖，不得 PASS 冻结/
发布。G-K2、ADR-007/009、节点放置、FR12 NOT_CAPTURED 是待 Gemini
终审裁定项，不是代码缺陷（§6）；裁定前结论只能是 PASS-WITH-FIXES
（代码）+ 门禁 FAIL（规格层）。

全量测试自跑：`pytest -q -p no:cacheprovider` → **463 passed in 34.50s**，
与声称一致。

## 1. P1-3 假设门绕过：已关闭

- `decay.py`：`input_ok = validation is not None and validation.ok`；
  `validation=None` → `MODEL_ASSUMPTION_UNCONFIRMED`、allowed=False。
- 独立复现（KS-A-01）：未确认 validation →
  MODEL_ASSUMPTION_UNCONFIRMED；`diagnose_kernel(estimate)`（不传）→
  MODEL_ASSUMPTION_UNCONFIRMED / False；随后 reconstruct 抛
  ValueError 拒绝。传 ok validation 仍 EXTRAPOLATION_ALLOWED，
  产品路径未误伤。

## 2. P1-1 / q=1 惩罚恢复与 ADR-009 α=1.4

- 默认 `penalty_scale_exponent=1.0`、`gcv_alpha=1.4`、节点最小间距
  0.010。API 强制：q≠1、α≠1.4（α=1 与 1.75 均实测抛 ValueError）、
  n_lambda≠31、sensitivity_factor≠1.05 全部拒绝——偏离不可经 API
  静默重选。惩罚即 BOOK §5.5 `‖D2 a‖` 原文，docstring 的
  「minimizer unchanged」在 q=1 下成立。
- α=1.4 论证（ADR-009）审查意见：论证结构完整且诚实——(i) 明说
  这是「GCV 选参细节」的**主张**、待终审裁定，不声称已定论，并给出
  裁定不利时的一行回退路径与 α=1 保留数值（ADR-008）；(ii) 文献
  依据（Kim & Gu 2004、Wood 2006 mgcv gamma=1.4）与问题特异性
  理由（噪声经 H 进入算子、iid 假设不成立）均成立；(iii) 选参
  协议防过拟合：调优集（910000）选、验证集（720000）核、gate 最后
  评，且明说 α 不按放行率调（α↑ 邻域变窄、超门槛 fixture 反而
  不再被敏感性拦下，16/16→9/16）——这是反 gaming 的正确披露。
  本复审不裁定 α 是否在 PLAN §14.2 内（T013 原判「准则变更超范围」
  与 ADR-009「选参细节」两种读法并存），留 Gemini 终审。
- 数值独立重算（三集全量重跑，非引用报告）：
  - gate 60 dB（12）：mean 3.32%、max 6.24%、3/12 超限
    （KS-A-02 5.28%、KS-B-02 6.23%、KS-C-03 6.24%），敏感性
    拒绝 12/12、放行 0/12；oracle-λ mean 2.84%、max 5.40%、
    **2/12 超限**。
  - tuning 910000（72）：mean 3.47%、RMS 4.05%、max 10.77%、
    16/72 超限、敏感性拒绝 81%、超限者 16/16 被拦；
    oracle mean 3.00%、max 7.44%、10/72 超限。
  - validation 720000（72）：mean 3.52%、RMS 4.01%、max 11.55%、
    15/72 超限、敏感性拒绝 71%、超限者 14/15 被拦；
    oracle mean 3.00%、max 11.24%、8/72 超限。
  与 ADR-009 表逐项吻合。oracle-λ（同基/同惩罚、稠密 λ 网格的
  逐 fixture 最优）在 gate 仍 2/12 超限，证明此估计器类内靠选参/
  节点/网格细节关不掉 G-K2——结论可信，非选参失误。

## 3. P1-2 / 病态构造测试：路径已证，校准仍待裁定

- 新增构造测试真实（自读 + 全量通过）：64 点窗 + 48 基 →
  cond ~4e16 >1e8，唯一失败项为 condition，状态
  REJECT_ILL_CONDITIONED；KS-B-02-n60 敏感性 >10% →
  REJECT_REGULARIZATION_UNSTABLE 且 reconstruct 被拒。cond/敏感性
  拒绝路径本身可达已证。
- KS-F 无噪仍靠衰减项拒绝（非 cond/敏感性），ADR-007 校准未回退、
  校准前证据保留——是否接受校准（改测试真值）仍是裁定项（§6），
  代码层无掩盖。

## 4. P2 逐项

| 项 | 结论 | 独立证据 |
|---|---|---|
| P2-1 复数静默截断 | 已修复 | CorrelationInput 与 Volterra 入口均抛 ValueError（as_real_float_array） |
| P2-2 NaN 抛 LinAlgError | 已修复 | NaN 输入 → INVERSION_FAILED 状态 |
| P2-3 options 放宽冻结阈值 | 基本修复（残 P3-1） | DiagnosticsOptions 放宽抛 ValueError（只许收紧、包络窗冻结）；n_lambda/敏感性因子/α/q 冻结校验。λ 网格**范围**仍可调，见 P3-1 |
| P2-4 归一化待确认状态 | 已修复 | run_pipeline：decision/report 均为 MODEL_ASSUMPTION_UNCONFIRMED、allowed=False、无重建 |
| P2-5 G-K5 频点过疏 | 已修复 | 默认 ω 网格 8×N（上限 8192）；T011 掩码点数 min 8 / 中位 26（原 1–14/中位 4），G-K5 误差 0.968%/0.425% |
| P2-6 JSON 元数据宽松 | 已修复 | 非 dict、无 metadata、synthetic="false"、seed="abc"、缺 correlation_kind 均抛 ValueError；合法输入正常 |
| P2-7 FR12 截图缺失 | 未修复（如实声明） | Playwright 未装、NOT_CAPTURED，README/T010 明示 → 裁定项（§6） |
| P2-8 节点放置不在 §14.2 明列 | 未裁定（已标记） | ADR-001/004/009 + basis.py docstring 明示待裁定 → 裁定项（§6） |
| P2-9 build_report 状态掩盖 | 已修复 | 拒绝决策 + FAILED 重建 → 报告保持 REJECT_KERNEL_NOT_DECAYED（测试 + 代码） |
| P2-10 敏感性带为常宽带 | 已修复 | 邻域核逐点 min/max 包络；实测 low≤K≤high、带宽非常量、图注「envelope (min/max, not a CI)」 |

## 5. 新发现（P0–P3）

- P0/P1/P2：无新发现。
- P3-1 λ 网格范围仍可经 options 调窄：`InversionOptions(lambda_min=1e-3,
  lambda_max=1e-2)` 实测被接受。ADR-009 声称网格保持 1e-10..1e3，
  但 API 只校验 0<min<max；调窄下界可截断 BOOK §5.5 敏感性邻域。
  UI 不暴露，属 API 硬化残项，建议与 α/q 一样冻结校验。
- P3-2 UI 文案未披露 robust α：侧边栏「Tikhonov D2 + GCV（31 点
  对数 λ 网格，BOOK §5.5）」与 GCV 图轴名「GCV」未提 α=1.4
  robust 准则；README/ADR 已披露，但界面文案易误读为普通 GCV
  原文。建议标注「稳健 GCV α=1.4（ADR-009，待终审裁定）」。
- P3-3 测试注释陈旧：test_hardening_t013 / test_decay_gate 多处
  「plain-GCV」注释为 ADR-008 时期遗留，现默认 α=1.4；断言本身
  仍成立，仅文档不一致。

## 6. 待 Gemini 终审裁定项（非代码缺陷）

1. **G-K2 FAIL**：gate 3/12 超限（max 6.24%）、oracle-λ 2/12 超限
   （max 5.40%）。门禁定义未窄化（repro diff 仅加掩码点数/RSS
   测量方式/文案），T011 汇总 Overall FAIL、README「已知未达
   门槛」明示、退出码非零——**FAIL 如实**。裁定选项：改惩罚形式
   （q=1.1 候选，gate 1/12 超仍 FAIL）、改门禁定义、或接受 FAIL；
   施工侧无权自改。
2. **ADR-009 α=1.4**：robust GCV 是否属 PLAN §14.2「GCV 网格细节」
   （§2 论证审查）。不利裁定 = 一行回退 α=1，数值已保留。
3. **ADR-007 fixture 校准**：KS-C/KS-F 具体参数值是否属冻结真值；
   校准前证据在 archive_pre_calibration，可精确回退。
4. **节点放置**（ADR-001/004/009，二次间距 + 最小间距 0.010）：
   BOOK 未规定、§14.2 未明列，需记录性裁定。
5. **FR12 NOT_CAPTURED**：Playwright 截图补拍或正式豁免（T014 前）。

以上五项裁定前，项目不得以 PASS 冻结；代码层无阻断项。
