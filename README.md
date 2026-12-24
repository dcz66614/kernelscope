# KernelScope (P064)

> **Status: FAIL — honest negative archive.** Final review R2
> (Gemini Neon High, 2026-12-23) returned **FINAL_VERDICT: FAIL**.
> The G-K2 gate (per-fixture kernel error <=5% under 60 dB noise) was
> not met: mean 3.32%, max 6.24%, 3/12 fixtures over the limit, and
> this is a statistical limit of the estimator class (oracle-lambda
> still fails 2/12). The gate was not weakened. This repo is published
> as an honest FAIL/negative-result archive, not as a passing product;
> a PASS would require a future SPEC 2.0 decision. Synthetic data only.
> Note: this banner was added for public release; the frozen release
> archive manifest (`release/SHA256SUMS.txt`) refers to the pre-banner
> README.

短时相关函数的记忆核反演、衰减诊断与长时间重建实验室。

输入一段短时、归一化的平衡自相关函数 C(t)，用积分化广义主方程
`1 - C(t) = ∫₀ᵗ K(s) H(t-s) ds`（`H(t) = ∫₀ᵗ C(u) du`）反演记忆核 K(t)，
量化反演是否稳定、记忆是否真正衰减；只有全部冻结准入门槛通过时，才用
有限记忆核重建更长时间的相关函数与相关频谱。任何关键门槛失败，产品
拒绝外推、不生成预测曲线，并逐项说明原因。

## 科学边界（先读）

- 仅支持实值标量、归一化（C(0)=1）、满足 Ċ(0)=0 的平衡自相关函数；
  输入时必须显式确认这一假设，未确认不外推。
- 本项目是**合成数据条件下的数值方法演示与诊断**，不声称已在真实 MD
  轨迹、实验谱或其他体系上证明准确性。全部验证样本都是固定 seed 的
  合成 fixture（0 真人参与）。
- 频谱输出称为 correlation-derived spectrum（单边余弦变换），状态恒为
  `FINITE_HORIZON`：有限时长谱不冒充已收敛谱，不含量子修正、响应因子
  或仪器展宽，不标注为真实 IR/Raman/VSFG 谱。
- 不读取原始 MD 轨迹，不做多通道矩阵 GME、交叉相关或非平衡响应；
  不生成论文式结论，不调用 LLM。
- 预测上限 5× 观测窗（默认 3×），超过不允许；核被平滑截断为有限
  支持，不拟合未观测的长尾。

## 已知未达门槛（诚实记录）

60 dB 白噪声下逐 fixture 核误差 ≤5% 的门槛 **G-K2 未通过**：
在当前默认配置（SPEC 1.1 / ADR-010：稳健 GCV α=1.4 已转正 +
BOOK §5.5 原文 ‖D2 a‖ 惩罚 + 节点最小间距 0.010·窗长）下，
12 个 KS-A/B/C 60 dB fixture 平均误差 3.32%、最大 6.24%，3/12 超限
（KS-A-02/B-02/C-03-n60），且正则化敏感性门控放行 0/12——含噪
gate fixture 全部被拒绝外推，而不是给出预测；超门槛的 fixture
也被敏感性门控拒绝。40 dB 放行率 0/12。这一结果不被掩盖：
`python scripts/repro_p064.py` 全量门禁汇总因此以非零码退出，
细节见 `reports/T011_gate_summary.md` 与 `ADR.md`（ADR-009 记录
三集数值与稳健 GCV 论证；终审 R1 后经 SPEC 1.1 / ADR-010 转正：
α=1.4 已转正、KS-C 校准已批准、KS-F 按修订后 §11.1 口径（无噪靠
衰减检查、含噪靠敏感性拒绝）、q=1.1 惩罚不采用；G-K2 FAIL 归档，
终审 R2 FINAL_VERDICT: FAIL，路线 A 诚实 FAIL 归档，PASS 需未来
SPEC 2.0 规格决策）。
其余门槛（无噪误差、重建 RMSE、频谱误差、拒绝集 0 错误放行、
Oracle 一致性、可复现、性能、离线）均实测通过，数值见下表。

## 安装与启动（本地、离线）

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
streamlit run app.py --server.address 127.0.0.1
```

依赖精确版本见 `requirements.lock`，许可证清单见
`THIRD_PARTY_NOTICES.md`。安装完成后断网可启动、运行与导出：
服务只绑定 127.0.0.1，`.streamlit/config.toml` 关闭 usage stats，
无遥测、无外部 API/LLM/GPU 调用；导入数据只在本机进程内存处理，
导出是浏览器下载，默认不写入项目目录。离线实测证据（网络命名空间、
仅回环、无外网路由下启动+运行+导出）见
`reports/T012_privacy_offline.txt`。

界面五 Tab：数据检查 / 记忆核反演 / 衰减判定 / 长时重建与频谱 /
导出与报告。左侧可选择 84 个合成预设或导入本地 CSV/JSON；每个 Tab
顶部标注数据来源 `SYNTHETIC` 或 `LOCAL_IMPORT`（导入文件永不标为
合成）。拒绝状态下不显示预测曲线、不可下载重建 CSV；诊断结论在图
外以文本/表格呈现，图例隐藏不能隐藏诊断。PNG 可用各 Plotly 图
工具栏的下载按钮导出。

## 输入格式

CSV 两列 `time,C`（可带表头如 `time_ps,C`）或 JSON
（schema `kernelscope.correlation/v1`）：均匀严格递增时间网格、
64–4096 点、C(0)≈1、无 NaN/Inf，声明为 `equilibrium_autocorrelation`
并确认物理假设。不均匀网格、重复时间、非法长度、未归一化一律明确
拒绝，不静默修正；C(0) 微小偏差需用户明确确认后才在内存副本上
归一化，源文件不改写。

导出：`analysis.json`（输入摘要、算法版本、参数、条件数、GCV、
衰减门控逐项数值与阈值、状态、输入 SHA-256）、`kernel.csv`、
`spectrum.csv`，以及仅在门控通过时提供的
`correlation_reconstructed.csv`。

## 复现与门禁结果

```bash
python -m pytest -q
python scripts/repro_p064.py            # 全量 G-K1..G-K10（约 3 分钟）
python scripts/repro_p064.py --decay-gate
python scripts/repro_p064.py --reconstruction
python scripts/repro_p064.py --performance
python scripts/repro_p064.py --offline-check
python -m pip check
ruff check src tests scripts app.py
```

2026-12-23 实测（108 个门禁 fixture，`reports/T011_gate_summary.md`）：

| 门禁 | 结果 | 实测 |
|---|---|---|
| G-K1 无噪核误差 ≤5% | PASS | 最大 1.00%，放行 30/30（A/B/C 各 10/10） |
| G-K2 60 dB 核误差 ≤5% | **FAIL** | 最大 6.24%，平均 3.32%，3/12 超限，放行 0/12 |
| G-K3 40 dB ≤10% 或拒绝 | PASS | 放行 0/12（全拒绝），违规 0 |
| G-K4 重建 RMSE ≤5%（至 5×） | PASS | 外推区最大 0.616%（30 个通过门控） |
| G-K5 频谱误差 ≤5% | PASS | 矩形窗最大 0.968%，Hann 0.425%，掩码点数 min 8 / 中位 26 |
| G-K6 拒绝集错误放行 = 0 | PASS | 0/54（KS-D/E/F 全部，含无噪与噪声） |
| G-K7 Volterra Oracle ≤1e-10 | PASS | 最大差 2.2e-16 |
| G-K8 同 seed 可复现 ≤1e-10 | PASS | 最大差 0 |
| G-K9 512 点 5× P95 <2 s、内存 <512 MiB | PASS | 25 次 P95 1.19 s、中位 1.03 s、峰值 RSS 154.4 MiB（QR 求解后实测，`reports/T011_performance.json`） |
| G-K10 离线/无遥测 | PASS | 网络命名空间实测，见 T012 报告 |

敏感性放行率说明：60 dB 与 40 dB gate fixture 均放行 0/12。
稳健 GCV α=1.4 已消除普通 GCV 的灾难欠平滑（独立调优集最大误差
98.24% → 10.77%、放行 0/72 → 13/72，验证集放行 20/72，见
`reports/gk2_tuning.md` ADR-009 节），但 12 个 gate seed 的敏感性
仍全部 >13%，冻结的正则化敏感性门控（1.05× GCV 邻域核差异
>10% 拒绝）因此拦下全部含噪 gate 估计，包括误差合格者；它同时
拦下了 G-K2 超门槛的 fixture。α 未按放行率调参（α 越大邻域越窄、
超门槛 fixture 反而不再被敏感性拦下，ADR-009 有量化）。

Fixture 参数校准（KS-C γ·窗长、KS-F 近抵消时间尺度）记录在
`ADR.md` ADR-007；终审 R1 / SPEC 1.1 已批准 KS-C 校准，KS-F 按
修订后 §11.1 口径验收（`docs/SPEC_1.1_AMENDMENT.md`）。校准前证据
（KS-C 无噪 0/10 放行、KS-F 无噪 10/10 放行）保留在
`reports/archive_pre_calibration/`，不删除。KS-F 无噪靠衰减检查
（尾部 RMS/截止）拒绝 10/10，含噪（60/40 dB）靠敏感性拒绝 8/8；
条件数 >1e8 分支由构造单元测试覆盖。

UI 验证方式：Streamlit AppTest 冒烟（`tests/e2e/test_ui_app.py`）
+ 本地服务器启动检查（`reports/T010_ui.txt`）；另有 Playwright
（dev-only，非运行时依赖）实拍五 Tab 截图 5 张、1440×2000，
已交付 `screenshots/`，哈希与拍摄方法见 `screenshots/README.md`。

## 结构

- `app.py` Streamlit 入口
- `src/kernelscope/core/` 数值内核（验证、Volterra 算子、B-spline 基、
  Tikhonov+GCV 反演、诊断/衰减门控、重建、频谱）
- `src/kernelscope/data/` 确定性合成真值（辅助状态 ODE + solve_ivp）
- `src/kernelscope/io/`、`report/` 本地导入导出与审计报告
- `src/kernelscope/ui/` Streamlit 五 Tab 界面（只呈现，不含算法）
- `tests/` unit / numerical / regression / e2e
- `scripts/repro_p064.py` 复现与门禁证据脚本
- `reports/` 实测报告（含校准前归档）

## 许可证

MIT（见 `LICENSE`）。第三方依赖保留各自许可证，见
`THIRD_PARTY_NOTICES.md`。
