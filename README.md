# Financial Audit Fact Verification

基于阿里云百炼Qwen-VL模型的财务审计事实验证项目，使用大语言模型分析财务报表图像，判断财务陈述的准确性。

## 项目概述

本项目实现了自动化的财务事实验证流程，能够：

- 📊 从财务数据集中提取表格图像
- 🤖 使用Qwen-VL模型进行事实验证
- 🎯 生成带bbox标注的可视化结果
- ⚡ 支持实时并发处理，遵守API限流规则
- 📈 提供详细的准确率统计和分析

## 功能特性

### 数据处理
- 支持FinAR-Bench财务数据集
- 自动提取Markdown表格并转换为图像
- 智能识别财务报表类型（利润表、资产负债表、现金流量表）

### 事实验证
- 基于Qwen-VL-max模型的视觉语言理解
- 支持多种财务陈述类型验证
- 智能JSON解析和错误处理

### 可视化
- 自动生成bbox标注图像
- 支持多证据点标注
- 坐标映射和尺寸适配

### 性能优化
- 精确的速率限制控制（RPM=1200, RPS=20）
- 多线程并发处理
- 实时进度条和时间预估
- 自动重试和错误恢复

## 环境要求

- Python 3.8+
- 阿里云百炼API Key
- 8GB+ 内存推荐

## 安装步骤

1. **克隆项目**
   ```bash
   git clone https://github.com/your-username/financial_audit.git
   cd financial_audit
   ```

2. **创建虚拟环境**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Linux/Mac
   # 或
   .venv\Scripts\activate  # Windows
   ```

3. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

4. **设置API Key**
   ```bash
   export DASHSCOPE_API_KEY="sk-your-api-key"
   ```

## 快速开始

### 1. 下载数据集
```bash
python data/download_dataset.py
```

### 2. 提取表格图像
```bash
python data/extract_tables.py
```

### 3. 提取单表陈述
```bash
python data/extract_single_table_statements.py
```

### 4. 运行事实验证
```bash
python data/advanced_realtime_verification.py
```

## 项目结构

```
financial_audit/
├── data/                           # 数据处理脚本
│   ├── download_dataset.py         # 数据集下载
│   ├── extract_tables.py           # 表格图像提取
│   ├── extract_single_table_statements.py  # 单表陈述提取
│   ├── extract_profit_statements.py        # 利润表陈述提取
│   ├── advanced_realtime_verification.py   # 主验证脚本
│   └── annotate.py                 # 标注工具
├── requirements.txt                # 项目依赖
├── .gitignore                     # Git忽略文件
└── README.md                      # 项目说明
```

## 核心脚本说明

### `advanced_realtime_verification.py`
主要的财务事实验证脚本，支持：
- 实时并发处理
- 精确速率限制
- 进度条显示
- 时间预估
- 自动bbox可视化

### `extract_tables.py`
从数据集文本中提取Markdown表格并生成图像：
- 支持多种财务报表格式
- 自动调整列宽和字体
- 清理0值显示

### `extract_single_table_statements.py`
从推理任务中提取单表事实陈述：
- 智能识别表格类型
- 过滤多表交叉陈述
- 生成标准化JSON格式

## 配置选项

在脚本中可以调整的关键参数：

```python
# 速率限制
RPM_LIMIT = 1200          # 每分钟请求限制
MAX_WORKERS = 15          # 最大并发线程数

# 模型参数
TEMPERATURE = 0.6         # 模型温度
MAX_TOKENS = 2048         # 最大生成token数

# 图像处理
MIN_PIXELS = 8 * 28 * 28  # 最小像素数
MAX_PIXELS = 16384 * 28 * 28  # 最大像素数
```

## 输出结果

### 验证结果文件
- `FinAR-Bench_profit_statements_results.json`: 完整的验证结果
- 包含原始陈述、模型判断、推理过程、关键证据等

### 可视化文件
- `data/bbox_visualizations/`: bbox标注图像
- 支持多证据点标注和颜色编码

### 统计信息
- 准确率统计
- 判断分布分析
- 处理时间报告

## 性能指标

基于测试数据的典型性能：
- **处理速度**: ~18 RPS (实际)
- **准确率**: 85%+ (根据测试数据)
- **并发能力**: 15个线程
- **API利用率**: 接近限流上限

## 故障排除

### 常见问题

1. **API Key未设置**
   ```
   请设置环境变量 DASHSCOPE_API_KEY
   ```

2. **图片文件不存在**
   ```
   确保已运行 extract_tables.py 生成表格图像
   ```

3. **JSON解析失败**
   ```
   脚本已内置自动清理和重试机制
   ```

### 调试建议

1. 先运行小批量测试（limit=2）
2. 检查网络连接和API配额
3. 查看详细日志输出

## 贡献指南

欢迎提交Issue和Pull Request！

1. Fork项目
2. 创建功能分支
3. 提交更改
4. 发起Pull Request

## 许可证

本项目采用MIT许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 致谢

- 阿里云百炼团队提供的Qwen-VL模型
- SAIFS-AiHub提供的FinAR-Bench数据集
- 开源社区的贡献和支持

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交GitHub Issue
- 发送邮件至: your-email@example.com

---

⭐ 如果这个项目对你有帮助，请给个Star！
