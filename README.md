# AlarmFatigueSPCAnalyzer

ICU 监护仪报警疲劳 SPC 分析器——用统计过程控制（SPC）X-bar 控制图分析 ICU 监护仪报警频次异常时段，结合护士响应记录，输出报警疲劳高风险时段清单，供护理部和设备科决策参考。

## 项目背景

ICU 监护仪报警疲劳是临床护理中的重要安全问题。当监护仪报警过于频繁时，护士容易产生疲劳感，可能导致对真实危急报警的响应延迟或遗漏。传统上，护理部依靠人工经验判断报警高峰时段，缺乏客观的统计依据。

本工具通过统计过程控制（SPC）方法，对各科室各班次的报警频次进行 X-bar 控制图分析，自动检测：
- 报警次数超出统计控制限（UCL/LCL）的异常时段
- 连续多个班次报警频次持续上升的趋势异常
- 护士响应超时的高风险记录

帮助护理部和设备科用数据说话，科学调整报警阈值和排班策略。

## 功能特性

- **SPC 引擎**：X-bar 控制图、控制限计算、均值漂移检测、趋势异常检测
- **多维度分析**：按科室、按班次（白班/中班/夜班）聚合分析
- **报警类型分布**：血氧低/心率快/血压高/呼吸急促/设备离线等类型统计
- **护士响应分析**：响应超时记录标记与汇总
- **多科室对比**：ICU-1、ICU-2、ICU-3 并排对比视图
- **输出格式**：HTML 台账式报告（含控制图、异常表格）、JSON 数据导出

## 技术栈

- Python + pandas + statsmodels（数据分析与 SPC 统计）
- Click（命令行界面）
- Flask + Jinja2（Web 报告展示）
- matplotlib（控制图 SVG 导出）

## 快速开始

### 1. 安装

```bash
pip install -e .
```

### 2. 准备数据

输入文件为 CSV 或 Excel 格式，包含以下字段：

| 字段名 | 说明 | 示例 |
|--------|------|------|
| `record_id` | 记录编号 | R001 |
| `patient_id` | 患者编号 | P001 |
| `department` | 科室 | ICU-1 |
| `bed_no` | 床位号 | 01 |
| `alarm_timestamp` | 报警时间 | 2024-01-01 08:30:00 |
| `alarm_type` | 报警类型 | 血氧低/心率快/血压高/呼吸急促/设备离线 |
| `severity` | 严重级别 | critical/warning/info |
| `nurse_confirm_time` | 护士确认时间 | 2024-01-01 08:32:00 |
| `shift` | 班次 | 白班/中班/夜班 |

> 提示：本项目自带 `data/alarm_sample.csv` 模拟数据（539条记录），可直接用于测试。

### 3. 运行分析

**CLI 模式（适合批量处理和自动化）：**

```bash
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html
```

**Web 模式（适合交互式探索）：**

```bash
python -m alarm_fatigue_spc web --port 5000
# 浏览器打开 http://localhost:5000
```

## 目录结构

```
alarm-fatigue-spc-analyzer/
├── src/
│   └── alarm_fatigue_spc/
│       ├── __init__.py
│       ├── loader.py          # 数据加载模块
│       ├── spc_engine.py      # SPC 分析引擎
│       ├── report_generator.py # HTML 报告生成
│       ├── cli.py             # Click CLI
│       └── web.py             # Flask Web
├── data/
│   └── alarm_sample.csv       # 模拟数据
├── templates/
│   └── report_template.html   # 报告模板
├── tests/
│   └── ...
├── requirements.txt
├── README.md
└── buymeacoffee.png
```

## 安装

```bash
pip install -e .
```

## 使用方法

### CLI 使用

```bash
# 基本分析
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html

# 按科室筛选
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html --department ICU-1

# 自定义控制限参数
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html --sigma 3 --min-samples 10

# 导出 JSON
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output result.json --format json
```

### Web 使用

```bash
python -m alarm_fatigue_spc web --port 5000
```

然后在浏览器打开 http://localhost:5000，上传 CSV 文件即可生成报告。

## 输出说明

报告包含以下部分：

1. **控制图概览**：X-bar 控制图，展示各班次报警次数及控制限
2. **异常时段表格**：科室、班次、报警次数、异常类型（均值漂移/趋势上升）
3. **护士响应超时清单**：响应时间超过阈值（默认 5 分钟）的记录
4. **报警类型分布**：各类型报警的占比统计

## CLI 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--input` | 输入 CSV 文件路径 | 必填 |
| `--output` | 输出报告路径 | 必填 |
| `--department` | 筛选科室 | 全部 |
| `--severity` | 筛选严重级别（critical/warning/info） | 全部 |
| `--shift` | 筛选班次（白班/中班/夜班） | 全部 |
| `--sigma` | 控制限倍数（σ） | 3 |
| `--min-samples` | 最小样本数 | 10 |
| `--trend-n` | 趋势检测灵敏度（连续 N 点上升） | 5 |
| `--format` | 输出格式（html/json） | html |

## 技术架构

```
+----------------+     +------------------+     +------------------+
|   CSV/Excel    | --> |   Loader 模块    | --> |   聚合数据       |
+----------------+     +------------------+     +------------------+
                                                        |
                                                        v
+----------------+     +------------------+     +------------------+
|   HTML 报告    | <-- |  Report 模块     | <-- |   SPC 引擎       |
+----------------+     +------------------+     +------------------+
        |                                               |
        v                                               v
+----------------+     +------------------+     +------------------+
|   CLI / Web    | --> |  整合调用        | --> |   异常检测结果   |
+----------------+     +------------------+     +------------------+
```

## 开发

```bash
# 安装开发依赖
pip install -e ".[dev]"

# 运行测试
pytest --cov=src

# 代码检查
ruff check src/ tests/
```

## License

MIT License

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
