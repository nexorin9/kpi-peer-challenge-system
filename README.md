# KPI Mutual Peer Challenge System

医院科室KPI数据透明化横向挑战平台。

将医院科室KPI数据透明化，构建可横向"挑战"的平台。科室可查阅其他科室KPI，发现异常可发起挑战，系统记录挑战历史和响应质量，形成横向绩效监督机制。

## 功能特性

- **数据导入**：支持 CSV/Excel 格式导入科室基础信息和KPI数据
- **KPI对比分析**：多科室KPI柱状图、雷达图、热力图对比
- **异常检测**：Z-score、IQR、偏离度等多种异常检测方法
- **挑战管理**：发起挑战、回应挑战、仲裁结果全流程记录
- **科室画像**：多维度科室KPI画像生成，含优势/弱势指标分析
- **趋势分析**：KPI时序趋势图，支持异常点标记
- **报告生成**：HTML格式科室画像报告和全院综合报告
- **Web界面**：Streamlit 交互式仪表盘，支持数据上传和下载

## 快速开始（5步上手）

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动Web应用

```bash
streamlit run app.py
```

### 3. 加载示例数据

在Web界面左侧边栏点击"使用示例数据"按钮。

### 4. 查看KPI对比

切换到"科室KPI对比"页面，选择指标和科室进行对比分析。

### 5. 发起挑战

切换到"挑战管理"页面，选择目标科室和异常指标，发起挑战。

## CLI 命令参考

### 数据导入

```bash
# 导入KPI数据
python -m src.main import-kpi --data-dir data/

# 导入科室信息
python -m src.main import-departments --data-dir data/
```

### 数据查看

```bash
# 列出所有科室
python -m src.main list-departments

# 列出KPI记录（可选：指定指标名称）
python -m src.main list-kpis --kpi-name "平均住院日"

# 分析指定KPI指标（显示统计、排名、异常检测）
python -m src.main analyze --kpi-name "床位使用率"

# 分析时检查异常
python -m src.main analyze --kpi-name "床位使用率" --check-anomaly
```

### 挑战管理

```bash
# 发起挑战
python -m src.main challenge-create --initiator 内科 --target 外科 --kpi 床位使用率 --reason "明显偏高" --evidence "本月均值98.8%，全院均值87.2%"

# 查看挑战列表
python -m src.main challenge-list

# 筛选待回应的挑战
python -m src.main challenge-list --status pending

# 回应挑战
python -m src.main challenge-respond --challenge-id 1 --response "已核实，数据因急诊高峰导致临时上升"
```

### 报告生成

```bash
# 生成科室报告
python -m src.main report-dept --dept-id D001

# 生成全院报告
python -m src.main report-full

# 指定输出目录
python -m src.main report-dept --dept-id D001 --output-dir reports/
```

### 参数说明

- `--data-dir`：数据目录路径（默认：data/）
- `--output-dir`：输出目录路径（默认：reports/）
- `--kpi-name`：KPI指标名称
- `--status`：挑战状态筛选（pending/responded/resolved）
- `--check-anomaly`：分析时执行异常检测

## Web 应用

启动 Streamlit Web 界面：

```bash
streamlit run app.py
```

### 页面说明

1. **概览仪表盘**：显示KPI概览统计、待处理挑战数量
2. **科室KPI对比**：多科室KPI柱状图对比，支持指标筛选
3. **挑战管理**：发起挑战、查看挑战列表、回应挑战、查看统计
4. **科室画像**：科室雷达图、优势/弱势指标、改进建议、报告下载
5. **趋势分析**：KPI时序趋势、异常点标记、多指标对比

## 项目结构

```
kpi-peer-challenge-system/
├── data/                      # 示例数据
│   ├── sample_departments.csv    # 科室基础信息
│   ├── sample_kpi_data.csv       # KPI数据（8科室×10指标×6月）
│   └── sample_challenges.json     # 示例挑战记录
├── src/                       # 源代码
│   ├── __init__.py
│   ├── data_models.py           # 数据模型定义
│   ├── data_loader.py           # CSV/Excel数据导入
│   ├── department_manager.py    # 科室信息管理
│   ├── kpi_analyzer.py           # KPI统计分析引擎
│   ├── anomaly_detector.py       # 异常检测模块
│   ├── challenge_manager.py      # 挑战管理模块
│   ├── department_profiler.py    # 科室画像生成
│   ├── chart_generator.py        # 可视化图表生成
│   ├── report_generator.py       # HTML报告生成
│   └── main.py                   # CLI主程序
├── templates/                  # HTML模板
│   └── report_template.html
├── reports/                    # 生成的报告输出目录
├── app.py                     # Streamlit Web应用入口
├── requirements.txt           # Python依赖
└── README.md
```

## 示例数据说明

| 文件 | 说明 |
|------|------|
| `sample_departments.csv` | 8个模拟科室（内科、外科、儿科、妇产科、急诊科、ICU、手术室、门诊部） |
| `sample_kpi_data.csv` | 8科室 × 10指标 × 6个月 = 480条KPI记录 |
| `sample_challenges.json` | 5条示例挑战记录（涵盖发起、回应、仲裁全流程） |

### KPI指标说明

| 指标名称 | 方向 | 说明 |
|---------|------|------|
| 平均住院日 | 越低越好 | 科室平均住院天数 |
| 床位使用率 | 越高越好 | 床位占用百分比 |
| 药占比 | 越低越好 | 药品收入占比 |
| 耗占比 | 越低越好 | 耗材收入占比 |
| 术前平均住院日 | 越低越好 | 手术前平均住院天数 |
| 院内感染率 | 越低越好 | 院内感染发生率 |
| 危急值报告率 | 越高越好 | 危急值及时报告比例 |
| 归档率 | 越高越好 | 病历归档完成率 |
| 平均费用 | 越低越好 | 患者平均费用 |
| 满意率 | 越高越好 | 患者满意度 |

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
