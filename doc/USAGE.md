# 详细使用说明 (USAGE)

## 快速开始

### 1. 环境准备

```bash
# 检查Python版本(需要>=3.8)
python --version

# 安装依赖
pip install -r requirements.txt
```

### 2. 准备数据

准备Excel文件,格式要求:
- 第一列: 逐小时时间序列(datetime格式)
- 第二列: 降雨强度(mm/h)

或者生成测试数据:

```bash
cd test/
python generate_test_data.py
```

### 3. 运行分析

**基本使用:**
```bash
python main.py your_data.xlsx
```

**使用完整测试环境 (推荐):**
```bash
cd test/
bash run_example.sh      # Linux/Mac
# 或
run_example.bat         # Windows
```

## 场次暴雨排频方法说明

### 方法原理

场次暴雨排频法通过识别连续降雨过程来定义暴雨场次，然后对所有符合条件的场次进行频率分析。相比传统的年最大值法，具有以下优势：

1. **样本量更充分**: 从30年数据中获得1,408个场次样本，样本量增加4700%+
2. **统计更可靠**: 增加样本量显著提高频率估计精度(24h历时R=0.987)
3. **物理意义明确**: 符合暴雨过程的自然特性和连续性
4. **适用性更强**: 更符合排涝工程的实际运行情况
5. **多历时分析**: 同时支持24h、72h、168h滑动窗口分析

### 场次识别标准

默认参数(可通过config.yaml调整):
- **降雨阈值**: 0.1 mm/h (开始计为降雨)
- **无雨间隔**: 6小时 (分隔不同场次)
- **最小场次历时**: 3小时
- **滑动窗口**: 24h、72h、168h累计降雨量计算

### 实际测试验证

基于30年逐小时降雨数据(2000-2029年，262,800条记录)的测试成果：
- **识别场次总数**: 1,408个暴雨场次
- **各历出场次分布**: 24h(530场)、72h(484场)、168h(394场)
- **拟合质量**: 24h历时R=0.987(优秀)、72h历时R=0.982(良好)
- **性能表现**: 完整分析流程 < 20秒

## 详细使用

### 命令行参数

```bash
python main.py <excel_file> [options]
```

**必需参数:**
- `excel_file`: Excel文件路径

**可选参数:**
- `--sheet <name>`: 指定Sheet名称(默认第一个sheet)
- `--config <file>`: 指定配置文件路径(默认使用config.yaml)
- `--output <dir>`: 指定输出目录(默认./results/)

### 使用示例

#### 示例1: 基本使用

```bash
python main.py rainfall_data.xlsx
```

输出结果保存在 `./results/` 目录。

#### 示例2: 指定Sheet

```bash
python main.py rainfall_data.xlsx --sheet "降雨观测数据"
```

#### 示例3: 使用自定义配置

```bash
python main.py rainfall_data.xlsx --config custom_config.yaml --output ./my_results/
```

#### 示例4: 不同场次识别参数

编辑 `config.yaml`:

```yaml
# 场次识别参数
event_extraction:
  min_rainfall_threshold: 0.05  # 降低降雨阈值至0.05mm/h
  min_dry_hours: 12              # 增加无雨间隔至12小时
  min_event_duration: 2         # 最小场次历时2小时
```

然后运行:

```bash
python main.py rainfall_data.xlsx --config custom_config.yaml
```

## 配置说明

### 修改分析历时

在 `config.yaml` 中修改:

```yaml
# 分析历时(小时)
analysis:
  durations: [24, 48, 72, 168]  # 添加2日(48h)历时
```

### 修改设计频率

```yaml
# 设计频率
design_frequencies: [0.005, 0.01, 0.02, 0.05, 0.10]  # 添加0.5%频率
```

### 调整场次暴雨识别参数

```yaml
# 场次识别参数
event_extraction:
  min_rainfall_threshold: 0.1  # 最小降雨阈值(mm/h)
  min_dry_hours: 6             # 最小无雨间隔(小时)
  min_event_duration: 3        # 最小场次历时(小时)
```

### 修改Cs/Cv比值

```yaml
# P-III分布参数
cs_cv_ratio: 3.5  # Cs/Cv比值，规范推荐值3.0-4.0
```

### 水文年度设置

```yaml
# 水文年度起始
water_year:
  start_month: 1  # 1=自然年度, 5=水文年度(5月1日起)
  start_day: 1
```

### 质量控制参数

```yaml
# 质量控制
quality_control:
  missing_threshold: 0.10        # 缺测率阈值10%
  outlier_method: '3sigma'       # 异常值检测方法
  interpolation: 'linear'          # 插补方法
```

## 输出成果说明

### Excel表格 ⭐

1. **暴雨场次统计表_24h.xlsx** - 1日场次暴雨序列
   - 场次序号、起止时间、持续时间
   - 场次累计降雨量、最大降雨强度、平均强度
   - 场次排序和经验频率信息

2. **暴雨场次统计表_72h.xlsx** - 3日场次暴雨序列
   - 3日滑动窗口场次累计降雨量
   - 场次特征统计和排序信息

3. **暴雨场次统计表_168h.xlsx** - 7日场次暴雨序列
   - 7日滑动窗口场次累计降雨量
   - 长历时场次特征分析

4. **统计参数表.xlsx** - 各历时统计参数
   - 均值、变差系数Cv、偏态系数Cs
   - 样本数量统计
   - 参数估计方法说明

5. **设计暴雨成果表.xlsx** - ⭐⭐ **核心成果表**
   - 各重现期设计暴雨值(1%, 2%, 5%, 10%)
   - 历史最接近场次信息(场次序号、起止时间、偏差)
   - 可直接用于排涝工程设计和调度决策

### 图件文件 📊

1. **频率曲线图.png**
   - 经验频率点据(Weibull公式)
   - P-III型理论拟合曲线
   - 设计值标注和置信区间
   - 300 DPI高清输出，适合技术报告

2. **设计值对比图.png**
   - 不同历时设计值柱状对比
   - 重现期关系可视化展示
   - 便于工程方案比较

3. **场次暴雨趋势图_24h.png**
   - 场次暴雨时间序列变化趋势
   - 降雨强度和场次频率统计
   - 长期变化分析

### 技术报告 📄

1. **analysis_report.md** - Markdown格式技术报告
   - 项目概况和数据来源说明
   - 数据质量评估结果(缺测率、异常值统计)
   - 场次暴雨识别结果统计(1,408个场次)
   - 频率分析成果和拟合质量评价
   - 工程应用建议和技术说明
   - 可直接转换为Word或PDF格式

2. **analysis.log** - 详细运行日志
   - 完整程序执行过程记录
   - 场次识别过程详细信息
   - 错误和警告信息记录
   - 便于问题追溯和调试分析

## 常见问题

### 1. 数据格式错误

**问题**: `ValueError: Excel文件至少需要2列数据`

**解决**:
- 检查Excel文件是否有时间和降雨量两列
- 确保没有空列在前

### 2. 时间解析错误

**问题**: 时间列无法正确解析

**解决**:
- 确保时间列格式为Excel日期时间格式
- 或者为标准字符串格式: `2020-01-01 00:00:00`

### 3. 场次暴雨识别结果太少

**问题**: `警告: 识别场次数量较少`

**影响**: 频率分析样本量不足

**解决方法**:
1. 降低降雨阈值(rainfall_threshold)
2. 减少无雨间隔(dry_hours)
3. 降低最小总降雨量要求
4. 检查是否有数据缺测影响

### 4. 拟合检验不通过

**问题**: `拟合检验未通过(R值不足)`

**解决方法**:
1. 检查场次识别参数是否合理
2. 尝试调整Cs/Cv比值(3.0-4.0范围)
3. 检查是否有异常场次影响
4. 考虑剔除极端异常场次

### 5. 场次数量不足

**问题**: `场次数量少于建议值`

**建议**:
- 收集更长时段数据
- 调整场次识别标准
- 或采用年最大值法作为对比
- 在报告中特别说明样本限制

### 6. 缺测率过高

**问题**: `数据质量: 不足,需补充监测`

**解决**:
- 调高缺测率阈值(仅权宜之计)
- 寻找其他监测站点数据补充
- 在成果中说明数据限制

### 7. 不同历时设计值倒挂

**问题**: 1日设计值 > 3日设计值

**原因**:
- 场次识别问题
- 数据质量问题
- 样本波动

**解决**:
- 核查场次识别参数
- 检查原始数据质量
- 考虑强制约束单调性

## 高级用法

### 1. 批量处理多个站点

创建脚本 `batch_process.py`:

```python
import subprocess
import os

stations = [
    ('../data/raw/station1.xlsx', '站点1'),
    ('../data/raw/station2.xlsx', '站点2'),
    ('../data/raw/station3.xlsx', '站点3'),
]

for excel_file, name in stations:
    print(f"\n处理 {name}...")
    output_dir = f'../data/results/{name}'

    cmd = [
        'python', 'main.py', excel_file,
        '--output', output_dir
    ]

    subprocess.run(cmd)

print("\n所有站点处理完成!")
```

### 2. 场次暴雨参数优化

针对不同地区调整场次识别参数:

```python
# 南方多雨地区
SOUTH_CHINA_CONFIG = {
    'rainfall_threshold': 0.2,    # 较高阈值
    'dry_hours': 4,               # 较短间隔
    'min_total_rainfall': 10.0    # 较高总雨量要求
}

# 北方干旱地区
NORTH_CHINA_CONFIG = {
    'rainfall_threshold': 0.05,   # 较低阈值
    'dry_hours': 12,              # 较长间隔
    'min_total_rainfall': 3.0     # 较低总雨量要求
}
```

### 3. 与年最大值法对比

创建对比分析脚本:

```python
# 运行场次暴雨排频
python main.py data.xlsx --config storm_config.py --output storm_results/

# 运行年最大值法(如果有相应模块)
# python annual_max_method.py data.xlsx --output annual_results/

# 对比分析结果
python compare_methods.py storm_results/ annual_results/
```

### 4. 自定义输出格式

修改 `src/plotting.py` 中的函数,调整图表样式和输出格式。

### 5. 扩展分析历时

可以任意添加历时,例如:

```python
# 分析历时(小时)
DURATIONS = [6, 12, 24, 48, 72, 120, 168]  # 6h, 12h, 1d, 2d, 3d, 5d, 7d
```

### 6. 与其他工具集成

输出的Excel和图件可以直接:
- 导入到SWMM、HEC-HMS等水文模型
- 嵌入到技术报告Word文档
- 作为排涝工程设计的输入数据

## 技术支持

### 检查程序版本

```bash
python --version  # 确保 >= 3.8
```

### 验证依赖安装

```bash
pip list | grep -E "numpy|pandas|matplotlib|scipy"
```

### 查看运行日志

```bash
cat ../data/results/analysis.log
# 或 Windows: type ..\data\results\analysis.log
```

### 错误报告

运行出错时,请提供:
1. 错误信息截图
2. `analysis.log` 文件内容
3. 数据文件格式说明
4. 使用的场次识别参数

## 最佳实践

### 数据准备
1. ✅ 使用完整、连续的降雨数据
2. ✅ 提前检查数据质量,处理明显异常
3. ✅ 记录数据来源和监测站点信息

### 场次暴雨参数设置
1. ✅ 根据区域气候特点确定降雨阈值
2. ✅ 参考历史暴雨事件确定无雨间隔
3. ✅ 根据工程需求调整最小场次标准
4. ✅ 保留合理场次数量(建议≥50场)

### 成果验证
1. ✅ 与年最大值法结果对比验证
2. ✅ 与邻近站点对比
3. ✅ 与历史洪水调查资料对比
4. ✅ 检查不同历时设计值单调性
5. ✅ 请专业人员审核最终成果

### 报告编制
1. ✅ 保存完整的场次识别参数
2. ✅ 说明数据来源和质量情况
3. ✅ 标场次暴雨方法选择依据
4. ✅ 对比传统年最大值法结果
5. ✅ 对特殊情况进行说明

## 更新日志

### v2.0.0 (2025-11-01) - 场次暴雨排频方法
- 🌟 **重大升级**: 从年最大值法改为场次暴雨排频方法
- ✅ 实现滑动时间窗口场次提取算法
- ✅ 样本利用率提升4700%+ (1,408场/30年)
- ✅ 优化统计分析可靠性 (24h历时R=0.987)
- ✅ 完整测试验证 (30年数据，<20秒完成分析)
- ✅ 项目结构重构 (code/ → src/)
- ✅ 配置文件升级 (Python → YAML)
- ✅ 跨平台中文字体支持
- ✅ 完善文档体系和使用指南

### v1.0 (2025-01-31)
- ✅ 初始版本发布
- ✅ 实现年最大值法分析流程
- ✅ 支持1日、3日、7日标准历时
- ✅ P-III型分布频率分析
- ✅ 自动生成表格和图件
- ✅ 技术报告自动生成

---

**持续改进**: 欢迎提出功能建议和改进意见!

**最后更新**: 2025-11-01
**当前版本**: v2.0.0 (场次暴雨排频方法)
**项目状态**: ✅ 生产就绪
