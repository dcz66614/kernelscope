# P064 KernelScope T013 独立审查

审查对象：HEAD `24e21db`（452 tests）。规格：`PROJECT_BOOK.md`（下称 BOOK）、
`IMPLEMENTATION_PLAN.md`（下称 PLAN）、`SPEC_FREEZE.md`。审查为只读，未改源码；
所有 P0/P1 均给出独立复现命令并已实际运行（仓库 `.venv`，
`TMPDIR=~/workspace/p064-establishment/tmp`，工作目录为仓库根）。

## REVIEW_VERDICT: FAIL

理由：量化门禁 G-K2 实测未达冻结阈值（P0-1），且 ADR-005/ADR-002 的惩罚与
GCV 准则、ADR-007 的 fixture 参数校准超出 PLAN §14.2 允许的 ADR 范围，
须规格负责人裁定（P1-1、P1-2）。按 PLAN §8，T013 无 P0/P1 后才进入 T014；
当前不得以 PASS 冻结。需要强调：G-K2 的 FAIL 被门禁脚本、README 与
`reports/T011_gate_summary.md` 如实报告、总体退出码非零，没有掩盖；
其余九项门禁的定义经逐条核对未发现把失败改写成通过的窄化（细节见 §4，
G-K5 有方法学保留但细网格复核结论不变）。

全量测试复核：`TMPDIR=... .venv/bin/python -m pytest -q -p no:cacheprovider`
→ **452 passed in 168.32s**，与声称一致。

## 1. 覆盖声明

逐行读完：`src/kernelscope/core/{types,validate,volterra,basis,inversion,
diagnostics,decay,reconstruct,spectrum}.py`、`data/synthetic.py`、
`io/{csv_io,json_io}.py`、`report/build_report.py`、
`ui/{layout,tabs,plots}.py`、`app.py`、`scripts/repro_p064.py`（全文）、
`ADR.md`、`reports/T011_gate_summary.md`、`reports/T012_privacy_offline.txt`、
`README.md`、`pyproject.toml`、`.streamlit/config.toml`、
`tests/numerical/oracle_forward.py`（全文）、`tests/numerical/gate_fixtures.py`、
BOOK §5–§16、PLAN §4/§7/§8/§13/§14.2、SPEC_FREEZE 全文。
测试文件以清单与关键用例名核对（未逐行读全部测试体）；数值结论以自跑
探针 + 全量 pytest + 性能复跑为准，不只引用报告数字。

## 2. FR01–FR13 核对

| FR | 结论 | 依据 |
|---|---|---|
| FR01 合成预设 | PASS（校准见 P1-2） | A–F 六族各 10 组 + A/B/C 60/40 dB 变体共 84，seed 固定（synthetic.py:217-252）；真值 ODE 独立于反演 |
| FR02 CSV/JSON 导入 | PASS（小疵 P2-6） | 两列/ schema 校验、NaN/重复/不均匀/长度 64–4096/C(0) 均拒绝（validate.py、csv_io.py:41-86、json_io.py:46-73） |
| FR03 假设检查 | 基本 PASS（P1-3、P2-1） | UI 强制勾选、未确认不外推；但 core API 可绕过、复数输入被静默截断 |
| FR04 Volterra Oracle | PASS | G-K7 双循环独立矩阵最大差 2.22e-16 ≤1e-10 |
| FR05 正则化反演 | 偏离（P1-1） | 输出 K/GCV/条件数/有效秩/残差齐全；但惩罚与 GCV 准则非 BOOK §5.5 原文 |
| FR06 敏感性 | PASS（准则随 P1-1） | 1.05× 邻域最大核差异，>10% 拒绝（inversion.py:99-111、decay.py:99-102） |
| FR07 衰减门控 | PASS | 五项冻结阈值 + 输入/残差项逐项 PASS/FAIL 与数值（decay.py 全文） |
| FR08 长时重建 | PASS | 仅 EXTRAPOLATION_ALLOWED 可运行、倍数限 2/3/5、>5× 抛错（reconstruct.py:62-71） |
| FR09 频谱 | PASS（P2-5 方法学） | 单边余弦变换、FINITE_HORIZON、单位/窗口/Δω 记录（spectrum.py） |
| FR10 导出往返 | PASS | 自测 CSV/JSON 往返最大差 0.0（%.17g / json float）；拒绝时不写重建 CSV 并删陈旧文件 |
| FR11 离线 | PASS | 无网络 import（自查 grep 零命中）、127.0.0.1、usage stats 关、网络命名空间实测（T012 报告） |
| FR12 视觉交互 | 部分（P2-7） | 五 Tab + AppTest 冒烟；Playwright 未装、截图 NOT_CAPTURED，README 如实声明 |
| FR13 可复现 | PASS（P3-4） | G-K8 最大差 0；门禁脚本只抽 3 个 fixture |

## 3. §5 数学契约核对

- 积分化方程 `1-C(t)=∫K(s)H(t-s)ds`、H 梯形（w0=1/2）、卷积权重
  w0=1/2/内部 1、b=1-C：volterra.py:17-63 与 §5.3–5.4 逐字一致，
  独立双循环复核差 2.22e-16。
- 三次 B-spline、默认 24 基、允许 12/24/32/48 且越界抛错
  （types.py:22-23、inversion.py:42-45）；基行和为 1（自测四种基数
  偏差 ≤4.4e-16）。节点放置（二次间距 + 最小间距）BOOK 未规定，
  属构造选择，但不在 PLAN §14.2 明列项内（见 §5 ADR 表）。
- GCV 31 点对数 λ 网格（1e-10..1e3）保留；但选择准则改为 robust GCV
  α=1.75、惩罚改为 `||D2 diag(s^(1-q)) a||`、q=1.1，均非 §5.5 原文
  `||D2 a||` + GCV 最小（P1-1）。
- 门控五项阈值与冻结值逐项一致：尾部 20% RMS ≤ 最大包络 5%、
  持续低于 5% 起点 ≤80% 窗、末段对数斜率 <0、敏感性 ≤10%、
  列归一化条件数 ≤1e8（types.py:152-163、decay.py:93-108）；
  另加残差 RMS ≤0.02 健全性界（ADR-006，未冻结数值，只会更严，
  映射为 INVERSION_FAILED）。包络为 10% 窗（≥5 点）滚动 RMS，
  振荡核零交叉不致假衰减。任一失败拒绝，状态优先级合理，
  全部检查结果始终报告。
- 重建：有限支持（T_K=t_max、末 10% 余弦渐变）、BDF2 + 梯形卷积、
  j=0 隐式项精确求解、默认 3×/最大 5×、发散（非有限或 |C|>10）→
  RECONSTRUCTION_FAILED 且截断曲线（reconstruct.py 全文；自测负核
  -50 触发 FAILED）。观测/预测线型区分在 plots.py:169-209。
- 频谱：`S(ω)=2∫C cos(ωt)dt` 梯形实现、恒 FINITE_HORIZON、
  只称 correlation-derived spectrum、Hann 一侧渐变且参数入报告
  （spectrum.py 全文）。ω 网格至 Nyquist、1024 点上限导致峰区
  频点过疏（P2-5）。

## 4. §12 门禁定义核对（scripts/repro_p064.py run_full）

| 门禁 | 定义是否窄化 | 复核 |
|---|---|---|
| G-K1 | 否 | 30 个无噪 A/B/C 最大误差 0.98%、最大 cond 8.54e4；通过式未要求 allowed=30/30（P3-5），实测恰为 30/30 |
| G-K2 | **否，FAIL 如实** | 逐 fixture ≤5%（repro:861-886），KS-B-02-n60 7.63% 超限被敏感性拒绝但仍判 FAIL，总体 FAIL、退出码 1 |
| G-K3 | 否 | 「≤10% 或拒绝」与 BOOK §12 原文一致（repro:887-901）；放行 1/12、违规 0、最大误差 37.34% 如实列出 |
| G-K4 | 否（更严） | 仅 gate-passing 34 个、全程与外推区 RMSE 双判 ≤5%（0.551%/0.616%），Oracle 5× 真值 |
| G-K5 | 方法学保留（P2-5） | 掩码 S>5% 峰值、双窗都判；但 ω 网格粗，掩码仅 1–14 点（中位 4）。自跑细网格（0–5、2001 点）最大误差 0.967%，与报告 0.969% 一致，PASS 结论稳健 |
| G-K6 | 否 | 拒绝集 = D/E/F 全部 54（无噪 30 + 60/40 dB 24），≥20 且错误放行 0（repro:917-930）；但 KS-F 是校准后靠衰减项拒绝、非病态触发（P1-2） |
| G-K7 | 否 | 8/33/65 点显式双循环 vs 生产矩阵，2.22e-16 |
| G-K8 | 抽样偏窄（P3-4） | 3 个 fixture 同 seed 重跑差 0 |
| G-K9 | 否 | 512 点 KS-C-04、25 次、P95 用 percentile(higher)（偏保守）、含验证→报告全管线、RSS 为隔离子进程 ru_maxrss；自跑复现 median 0.794s / P95 1.107s / max 1.123s / RSS 152.5 MiB，PASS（报告 P95 1.60s 亦 <2s） |
| G-K10 | 基本否（P3-6） | 静态 import 扫描 + unshare 网络命名空间内 AppTest/导出/Streamlit healthz 200；静态正则只查行首 import |

## 5. ADR-001..007 与 PLAN §14.2

PLAN §14.2 仅允许：Python 小版本、B-spline 默认基数、GCV 网格细节、
UI 组件布局；改方程/假设/门控阈值/最大预测窗/谱定义/测试真值须
上报审批。

| ADR | 裁定 |
|---|---|
| 001 二次节点间距 | BOOK 未规定节点放置，属基函数构造细节；不在 §14.2 明列项内，建议补记裁定（P2-8） |
| 002 robust GCV α=2 | 改 GCV 准则定义，非「网格细节」→ 超出（并入 P1-1） |
| 003 pandas 锁定 | 依赖冻结，合规 |
| 004 最小节点间距 0.008·t_max | 同 001，构造细节（P2-8） |
| 005 q=1.1 惩罚 + α=1.75 | 改 §5.5 惩罚形式与 GCV 准则 → 超出（P1-1） |
| 006 附加字段/残差界/包络与截断细节 | 只加字段、阈值未动；残差界 0.02 为新增未冻结数值但只更严，合规并已记录 |
| 007 KS-C/KS-F 参数校准 | 改 fixture 具体真值参数 → 按 §14.2 字面须审批（P1-2）；校准前证据完整保留在 archive_pre_calibration，做法透明 |

## 6. P0 清单

### P0-1 G-K2 未达冻结门槛，项目总体 FAIL
- 位置：reports/T011_gate_summary.md（G-K2 FAIL、Overall FAIL）；
  scripts/repro_p064.py:861-886 定义无窄化。
- 复现（已运行）：默认选项反演 KS-B-02-n60，
  `relative_kernel_error = 0.0763 > 0.05`（见 P1-1 复现输出第一行）；
  门禁汇总 mean 3.18%、max 7.63%、1/12 超限、放行 3/12。
- 影响：BOOK §12 GO 门槛未满足，不得 PASS 冻结/发布；须在不改
  阈值/真值的前提下改进方法，或由规格负责人正式变更门槛。
  超限 fixture 被敏感性门控拒绝、不外推，用户安全边界未破。

## 7. P1 清单

### P1-1 ADR-002/005 惩罚形式与 GCV 准则超出 PLAN §14.2，且影响实质
- 位置：types.py:112-122（gcv_alpha=1.75、penalty_scale_exponent=1.1）、
  inversion.py:58-59、85-87；inversion.py:4-7 docstring 称列缩放
  「minimizer is unchanged」，q≠1 时不成立。
- BOOK §5.5 冻结 `min ||Xa-b||² + λ²||D2 a||²` 与 31 点 GCV 最小；
  实现为 `||D2 diag(s^-0.1) a||` + robust GCV α=1.75。§14.2 只允许
  「GCV 网格细节」，准则与惩罚形式不在内。
- 复现（已运行，KS-B-02-n60）：
  ```
  default q1.1 a1.75  err=0.0763 lam=0.0171 sens=0.218
  BOOK    q1   a1     err=0.0497 lam=0.0171 sens=4.824
  q1      a1.75       err=0.0497 lam=0.0171 sens=0.112
  q1.1    a1          err=0.0763 lam=0.0171 sens=6.387
  ```
  即 q=1.1 使该 fixture 误差 4.97%→7.63%（ADR 记录其在调优集上
  平均更优，此处只证明偏离有实质影响、非等价变换）。
- 影响：算法契约偏离未经 §14.2 授权；须规格负责人裁定接受并修订
  规格，或回退 q=1/α=1 并重跑全部证据。

### P1-2 ADR-007 fixture 参数校准按 §14.2 字面属改测试真值，须裁定
- 位置：synthetic.py:74-85（KS-C γ·t_max∈[5.1,5.5]）、123-134
  （KS-F 时间尺度放大至 τ1/t_max≥1.1）；ADR.md ADR-007。
- 校准前 KS-C 无噪 0/10 放行、KS-F 无噪 10/10 放行（错误放行），
  校准后 10/10 与 0/10。BOOK §11 只冻结参数族、§11.3 给 KS-A 示例
  值，故「具体值未冻结」有文本依据；但 §14.2 明列改测试真值须审批，
  且 KS-F 校准后靠衰减项（尾 RMS/截止）拒绝，条件数/敏感性在无噪
  时从不触发——「病态/近抵消」族实际未验证病态拒绝路径，
  G-K6 的 0/54 因此不覆盖 BOOK §11.1 对 KS-F 的预期机制。
- 复现（已运行）：`reports/archive_pre_calibration/` 与现行
  T011 汇总 allow_rates 对照（clean_KS_C 0/10→10/10、
  rejection 含 KS-F 10/10 allowed→0/54）；ADR-007 自述探针
  cond≤9.1e4、敏感性≤0.25%。
- 影响：门禁通过性依赖校准后参数；须负责人裁定接受（并建议补
  真正触发 cond/敏感性的病态 fixture 或改族名说明），或回退归档参数。

### P1-3 core API 假设门可绕过：diagnose_kernel(validation=None) 默认放行
- 位置：decay.py:80 `input_ok = validation is None or validation.ok`。
- 复现（已运行）：KS-A-01 以 assumption_confirmed=False 构造，
  validate → MODEL_ASSUMPTION_UNCONFIRMED；但
  `diagnose_kernel(estimate)`（不传 validation）→
  EXTRAPOLATION_ALLOWED，随后 reconstruct_correlation 成功输出
  3× 曲线（t_end=6.0）。UI 管线（layout.py:159）始终传 validation，
  产品路径安全；但 §5.1.6「未确认不得进入外推」在 core 组合层
  无强制，PLAN §4.2 的 diagnose 签名本身亦无 validation 参数。
- 影响：任何绕过 UI 的调用方默认得到放行。修法：将 validation 改为
  必填，或 None 时 input_ok=False。

## 8. P2 清单

- P2-1 复数输入静默截断：types.py:65-67 `np.array(...,dtype=float64)`
  对复数只发 ComplexWarning 并丢虚部。自测 C+0.5i·sin(t) →
  validate READY。违反 §5.1.1 实值要求（CSV/JSON 路径不可达，
  仅 Python API）。应在 __post_init__ 拒绝复数。
- P2-2 非有限输入使反演抛 LinAlgError 而非 INVERSION_FAILED：
  inversion.py:64 SVD 在 try 之外。自测 C 含一个 NaN →
  `LinAlgError: SVD did not converge`。导入路径先拒绝 NaN，
  但 run_pipeline/core 直调会崩溃而非给出状态。
- P2-3 冻结阈值与网格参数可经 options 任意放宽且无范围校验：
  自测 DiagnosticsOptions 全放宽 → KS-D 常数核 EXTRAPOLATION_ALLOWED；
  InversionOptions(n_lambda=5) 网格变 5 点、n_lambda=0 抛
  ValueError（argmin 空序列）。UI 不暴露这些参数，属 API 硬化问题；
  建议冻结 dataclass 或校验下限（阈值不得宽于冻结值、n_lambda=31）。
- P2-4 归一化待确认时报告状态仍为 EXTRAPOLATION_ALLOWED：
  layout.py:141-164 阻止重建，但 decision/report 状态不变。
  自测 C×(1-1e-9)：blocked=True、decision/report 均为
  EXTRAPOLATION_ALLOWED、reconstruction=None。导出 analysis.json
  会记录「允许」而无预测，审计语义不一致。
- P2-5 G-K5 频点过疏：spectrum.py:64-68 ω 至 Nyquist、≤1024 点，
  Δω≈0.3–0.6，掩码点数 1–14（中位 4）。细网格复核最大误差
  0.967% 与报告一致，结论不翻，但门禁证据强度弱；建议 ω 网格
  按峰区加密或在报告中记录掩码点数。
- P2-6 JSON 导入元数据宽松：json_io.py:48 非 dict 输入抛
  AttributeError 而非 ValueError；metadata 缺失时默认
  equilibrium_autocorrelation/ps（假设被默认）；synthetic="false"
  字符串被 bool() 转为 True、seed="abc" 原样保留。自测均复现。
  UI 导入会强制 synthetic=False，故产品路径影响有限。
- P2-7 FR12 Playwright 缺失：AppTest 替代、截图 NOT_CAPTURED，
  README/T010 如实声明；BOOK §16 交付物含截图，T014 前须补或
  正式豁免。
- P2-8 ADR-001/004 节点放置不在 §14.2 明列项：BOOK 未规定放置，
  倾向构造细节，但应补一条负责人裁定记录，避免与 P1-1 同类争议。
- P2-9 build_report 状态掩盖：build_report.py:53-56 在 decision
  拒绝且 reconstruction 为 FAILED 时，报告顶层状态变
  RECONSTRUCTION_FAILED。自测 KS-D：decision=
  REJECT_KERNEL_NOT_DECAYED、report=RECONSTRUCTION_FAILED。
  正常管线不会给拒绝决策配重建，属 API 组合语义问题。
- P2-10 敏感性带为均匀尺度带而非邻域核包络：plots.py:63
  ±sens·RMS(K) 常宽带，图注已声明非置信区间；BOOK §6.3
  「正则化敏感性带」易被误读为逐点包络，建议改绘邻域核 min/max
  或在图题明示常宽。

## 9. P3 清单

- P3-1 spectrum.py 对 t0≠0 静默平移（自测 t+5 结果与 t0=0 差
  4e-13）；BOOK 定义积分自 0，宜拒绝或明示。
- P3-2 diagnostics.py:63-68 docstring 称窗口边缘 clipped，
  实现为整宽平移（diagnostics.py:77-79），文档与实现不符
  （ADR-006 记录的是平移版）。
- P3-3 export_analysis 会删除 out_dir 中陈旧
  correlation_reconstructed.csv（build_report.py:194-195，
  已文档化）；UI 导出预览中 exports 为临时目录路径而下载件为
  文件名（tabs.py:202-208、241-242），预览与下载不一致。
- P3-4 G-K8 只抽 3 个 fixture；FR13 字面为合成预设全集。
- P3-5 G-K1 通过式不含 allowed 条件（实测 30/30，无影响）；
  G-K10 静态扫描只查行首 import、pass 式不查下载按钮/图表数。
- P3-6 重建倍数只许 2/3/5（4× 被拒），严于 BOOK「最大 5×」，
  与 §6.5 UI 选项一致，非缺陷，仅记录。
- P3-7 get_fixture 返回缓存的同一可变对象（synthetic.py:342-351），
  调用方原地改 correlation 会污染缓存；as_input 已拷贝，
  产品路径安全。

## 10. 正面确认（防误判）

- 拒绝不可经 UI 绕过：无阈值/状态覆盖控件，正则化模式为单选
  冻结项，预测倍数上限 5×，拒绝时无预测图、无重建 CSV 下载，
  诊断在图外文本/表格呈现，图例隐藏不能隐藏结论
  （layout.py:210-251、tabs.py 全文、plots.py:169-173）。
- Oracle 独立性：tests/numerical/oracle_forward.py 零生产 import
  （仅 numpy；grep kernelscope 仅命中 docstring），RK4 与生产
  DOP853 异法交叉验证；合成真值不调用反演。
- 离线/隐私：产品代码无网络/LLM import，Streamlit 绑 127.0.0.1、
  关 usage stats，导入数据仅内存、导出为浏览器下载、
  导入文件永不标 SYNTHETIC（layout.py:103-125）。
- 导出往返精确（CSV/JSON 最大差 0.0）；异常路径中非法长度/
  不均匀/重复/NaN/C(0) 偏离/错误 schema/超 5×/发散均有明确
  拒绝或 FAILED 状态（P2-1/P2-2/P2-6 除外）。
- 452 tests 全过（自跑 168.32s）；G-K9 性能自跑复现 PASS；
  G-K2 FAIL 与 ADR-007 校准前证据均未掩盖。

## 11. 进入 T014 前的必要条件

1. P0-1：G-K2 达标，或规格负责人正式修订门槛（不得由施工侧改）。
2. P1-1/P1-2：负责人裁定 ADR-002/005/007 是否接受；接受则修订
   BOOK §5.5/§11 与 PLAN §14.2 记录，拒绝则回退并重跑全部证据。
3. P1-3：diagnose_kernel 假设门改必填/默认拒绝。
P2 建议同批修复；P3 可记录后放行。
