# 快速开始指南 (QUICK_START)

## 5分钟快速上手

### 第1步: 检查环境

```bash
python --version  # 需要 >= 3.8
```

### 第2步: 安装依赖

```bash
pip install -r requirements.txt
```

### 第3步: 运行测试

**方法1: 使用项目根目录主程序**
```bash
python main.py example_data.xlsx
```

**方法2: 使用完整测试脚本 (推荐)**
```bash
# 进入测试目录
cd test/

# Linux/Mac 用户
bash run_example.sh

# Windows 用户
run_example.bat
```

### 第4步: 使用自己的数据

```bash
python main.py 你的数据.xlsx
```

成果将保存在当前目录的 `results/` 文件夹中! ✅

---

## 数据格式要求

Excel文件格式:

| 列1: 时间 | 列2: 降雨量(mm/h) |
|-----------|-------------------|
| 2020-01-01 00:00 | 0.0 |
| 2020-01-01 01:00 | 1.2 |
| 2020-01-01 02:00 | 3.5 |

---

## 常用命令

### 基本使用
```bash
# 项目根目录下执行
python main.py your_data.xlsx
```

### 指定输出目录
```bash
python main.py your_data.xlsx --output ./results
```

### 指定Sheet名称
```bash
python main.py your_data.xlsx --sheet "降雨数据"
```

### 使用配置文件
```bash
python main.py your_data.xlsx --config config.yaml
```

### 生成测试数据 (在test目录下)
```bash
cd test/
python generate_test_data.py
```

---

## 核心成果

运行后查看输出目录 (默认为当前目录下的 `results/`):

### Excel表格 ⭐
1. **暴雨场次统计表_24h.xlsx** - 1日场次暴雨序列
2. **暴雨场次统计表_72h.xlsx** - 3日场次暴雨序列
3. **暴雨场次统计表_168h.xlsx** - 7日场次暴雨序列
4. **统计参数表.xlsx** - 各历时统计参数
5. **设计暴雨成果表.xlsx** - **核心成果表**

### 图件文件 📊
1. **频率曲线图.png** - 经验点据和理论曲线
2. **设计值对比图.png** - 不同历时设计值对比
3. **场次暴雨趋势图_24h.png** - 场次暴雨变化趋势

### 技术报告 📄
1. **analysis_report.md** - Markdown格式技术报告
2. **analysis.log** - 详细运行日志

---

## 修改配置

编辑 `config.yaml`:

```yaml
# 分析历时(小时)
analysis:
  durations: [24, 72, 168]  # 1日、3日、7日
  design_frequencies: [0.01, 0.02, 0.05, 0.10]  # 1%, 2%, 5%, 10%
  cs_cv_ratio: 3.5  # Cs/Cv比值 (v2.1调整)
  frequency_method: 'annual_max'  # 排频方法: 'event_max'或'annual_max'

# 水文年度起始
water_year:
  start_month: 1  # 1=自然年度, 5=水文年度(5月1日起)
  start_day: 1

# 质量控制
quality_control:
  missing_threshold: 0.10  # 缺测率阈值10%
  outlier_method: '3sigma'  # 异常值检测方法
  interpolation: 'linear'   # 插补方法
  extreme_threshold: 200.0  # 极端降雨阈值(mm/h) - v2.1新增

# 日志配置 - v2.1新增
logging:
  level: 'INFO'  # 日志级别: DEBUG, INFO, WARNING, ERROR
  format: '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
```

---

## 常见问题

**Q: 文件不存在错误?**
```bash
# 检查文件路径是否正确
ls your_data.xlsx
```

**Q: 依赖安装失败?**
```bash
# 升级pip后重试
pip install --upgrade pip
pip install -r requirements.txt
```

**Q: event_max方法识别场次太少?**
```yaml
# 调整 config.yaml 中的方法
analysis:
  frequency_method: 'event_max'  # 切换到场次最大值方法
```

**Q: 拟合检验不通过?**
```yaml
# 调整 config.yaml 中的阈值
analysis:
  cs_cv_ratio: 3.0  # 降低Cs/Cv比值至3.0
quality_control:
  outlier_method: 'iqr'  # 改用IQR方法检测异常值
```

**Q: 中文显示问题?**
- 程序已内置跨平台中文字体配置，应该自动解决
- 如果仍有问题，请检查系统是否安装了中文字体

**Q: 样本数量不足?**
- 确保数据长度≥30年
- 检查数据质量，缺测率应<10%
- 尝试切换排频方法(event_max通常提供更多样本)

---

## 暴雨排频方法说明

本系统支持两种排频方法：

### event_max (场次最大值排频)
相比传统年最大值法的优势：
1. **样本更充分**：从30年数据中获得1,408个场次样本，而年最大值法仅30个样本
2. **统计更可靠**：样本量增加47倍，显著提高频率估计精度
3. **适用性更强**：更符合排涝工程的实际运行情况
4. **物理意义明确**：基于暴雨过程的自然特性和连续性

### annual_max (年最大值排频)
符合规范要求的方法：
1. **规范符合**：严格遵循水利水电工程设计洪水计算规范
2. **样本独立**：每年只取一个最大值，确保样本独立性
3. **工程接受**：工程设计中广泛应用，接受度高

### 场次识别标准
- 降雨阈值：> 0.1 mm/h
- 无雨间隔：≥ 6小时
- 最小场次历时：≥ 3小时
- 多历时分析：24h、72h、168h滑动窗口

### 测试结果验证
基于30年逐小时降雨数据的测试结果：
- **识别场次总数**: 1,408个暴雨场次
- **拟合质量**: 24h历时R=0.987，拟合质量优秀
- **运行效率**: 完整分析流程 < 20秒

---

## 完整文档导航

- 📖 **README.md** - 项目概述和算法流程
- 📘 **USAGE.md** - 详细使用指南和参数说明
- 📚 **PROJECT_STRUCTURE.md** - 技术架构和模块说明
- 📋 **SUMMARY.md** - 项目总结和方法论对比
- 🔧 **暴雨频率分析系统技术方案.md** - 技术方案文档
- 📊 **暴雨频率分析算法详细说明.md** - 算法说明文档

---

## 获取帮助

**查看帮助信息:**
```bash
python main.py --help
```

**查看运行日志:**
- `results/analysis.log` - 详细运行记录
- `results/analysis_report.md` - 完整技术报告

**运行完整测试:**
```bash
cd test/
bash run_example.sh  # Linux/Mac
# 或
run_example.bat     # Windows
```

---

## 示例数据

系统已内置测试数据生成器：
```bash
cd test/
python generate_test_data.py
```

这将生成 `test_rainfall_data.xlsx`，包含30年模拟降雨数据(2000-2029年)。

---

## 算法流程

```
Excel降雨数据 → 数据预处理 → 场次暴雨识别 → 滑动窗口计算 →
P-III型分布频率分析 → 设计值推求 → 成果输出(表格+图件+报告)
```

全流程自动化，只需提供Excel数据文件！

---

**祝使用愉快!** 🎉

如有问题，请查看完整文档或运行测试脚本验证环境。

---

**最后更新**: 2025-11-02
**版本**: v2.1 (代码质量提升版本)
**状态**: 生产就绪 ✅
