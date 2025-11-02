#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
成果报告生成器
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
import openpyxl
from openpyxl.utils import get_column_letter
from datetime import datetime, timedelta
from .frequency_curve import (
    plot_frequency_curve,
    plot_comparison_chart,
    plot_trend_chart
)

logger = logging.getLogger(__name__)


class OutputManager:
    """成果输出管理器"""

    def __init__(self, config):
        """
        Parameters:
        -----------
        config : dict
            输出配置
        """
        self.output_dir = Path(config['output_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.save_figures = config.get('save_figures', True)
        self.figure_format = config.get('figure_format', 'png')
        self.save_tables_enabled = config.get('save_tables', True)
        self.table_format = config.get('table_format', 'xlsx')

    def save_tables(self, analyzer, design_results):
        """
        保存成果表格

        Parameters:
        -----------
        analyzer : FrequencyAnalyzer
            频率分析器对象
        design_results : list of dict
            设计暴雨结果
        """
        logger.info("保存成果表格...")

        # 准备所有要保存的数据框
        all_dataframes = {}

        # 1. 暴雨场次统计表 (仅当有场次数据时)
        if hasattr(analyzer, 'rainfall_events') and analyzer.rainfall_events:
            for duration, rainfall_event in analyzer.rainfall_events.items():
                # 提取场次信息
                events_data = []
                for i, event in enumerate(rainfall_event.events):
                    events_data.append({
                        '场次序号': i + 1,
                        f'{duration}小时累计雨量(mm)': round(event['cumulative_rainfall'], 1),
                        '最大雨量(mm)': round(event['max_rainfall'], 1),
                        '平均强度(mm/h)': round(event['avg_intensity'], 1),
                        '持续时间(h)': round(event['duration_hours'], 1),
                        '开始时间': event['start_time'].strftime('%Y-%m-%d %H:%M'),
                        '结束时间': event['end_time'].strftime('%Y-%m-%d %H:%M')
                    })

                df = pd.DataFrame(events_data)
                all_dataframes[f'暴雨场次统计表_{duration}h'] = df

      
        # 2. 设计暴雨成果表
        design_data = []
        for result in design_results:
            row = {
                '历时(小时)': result['duration'],
                '频率P(%)': round(result['frequency_P']*100, 1),
                '重现期T(年)': round(result['return_period_T'], 0),
                '设计雨量(mm)': round(result['design_value'], 1),
            }
            design_data.append(row)

        df_design = pd.DataFrame(design_data)
        all_dataframes['设计暴雨成果表'] = df_design

        # 3. 滑动求和数据表 (新增)
        sliding_sum_df = analyzer.get_sliding_sum_data()
        if sliding_sum_df is not None:
            all_dataframes['滑动求和数据表'] = sliding_sum_df
            logger.info("✅ 滑动求和数据表已生成")
        else:
            logger.warning("⚠️ 滑动求和数据表生成失败")

        # 4. 排序累积雨量表 (新增)
        sorted_data_by_duration = analyzer.get_sorted_sliding_data_by_duration()
        if sorted_data_by_duration:
            for duration, sorted_df in sorted_data_by_duration.items():
                sheet_name = f'{duration}h累积雨量排序'
                all_dataframes[sheet_name] = sorted_df
                logger.info(f"✅ {sheet_name}已生成，共{len(sorted_df)}条记录")
        else:
            logger.warning("⚠️ 排序累积雨量表生成失败")

        
  
        # 5. 参数统计表
        summary_data = {}
        for result in design_results:
            duration = result['duration']
            return_period = result['return_period_T']
            design_value = result['design_value']

            if duration not in summary_data:
                summary_data[duration] = {}
            summary_data[duration][return_period] = design_value

        # 获取所有重现期并排序
        all_return_periods = sorted(set(result['return_period_T'] for result in design_results))
        all_durations = sorted(summary_data.keys())

        # 构建汇总表数据
        summary_table_data = []
        for duration in all_durations:
            row = {'历时(小时)': duration}

            # 添加完整的统计参数信息
            if duration in analyzer.distributions:
                dist = analyzer.distributions[duration]
                gof = dist.goodness_of_fit

                # 根据数据源获取样本信息
                if hasattr(analyzer, 'rainfall_events') and analyzer.rainfall_events and duration in analyzer.rainfall_events:
                    # 使用场次数据
                    rainfall_event = analyzer.rainfall_events[duration]
                    sample_count = len(rainfall_event.events)
                    sample_type = "场次"
                elif hasattr(analyzer, 'sliding_windows') and analyzer.sliding_windows and duration in analyzer.sliding_windows:
                    # 使用年最大值数据
                    sliding_data = analyzer.sliding_windows[duration]
                    sample_count = len(sliding_data.values)
                    sample_type = "年"
                else:
                    sample_count = 0
                    sample_type = "-"

                # 添加统计参数列
                row[f'{sample_type}数'] = sample_count
                row['均值(mm)'] = round(dist.mean, 1)
                row['标准差(mm)'] = round(dist.std, 1)
                row['Cv'] = round(dist.cv, 3)
                row['Cs'] = round(dist.cs, 3)
                row['拟合检验R'] = round(gof['R'], 3)
                row['RMSE(%)'] = round(gof['RMSE_percent'], 1)
            else:
                row[f'{sample_type}数'] = '-'
                row['均值(mm)'] = '-'
                row['标准差(mm)'] = '-'
                row['Cv'] = '-'
                row['Cs'] = '-'
                row['拟合检验R'] = '-'
                row['RMSE(%)'] = '-'

            # 添加各重现期设计值列
            for rp in all_return_periods:
                if rp in summary_data[duration]:
                    row[f'{int(rp)}年一遇(mm)'] = round(summary_data[duration][rp], 1)
                else:
                    row[f'{int(rp)}年一遇(mm)'] = None
            summary_table_data.append(row)

        # 添加行总计和列统计
        if summary_table_data:
            # 按重现期排序的汇总表
            df_summary = pd.DataFrame(summary_table_data)
            all_dataframes['参数统计表'] = df_summary

        # 保存到单个Excel文件
        if self.table_format == 'xlsx':
            output_file = self.output_dir / '暴雨频率分析成果表.xlsx'

            # 定义工作表顺序
            sheet_order = ['参数统计表', '设计暴雨成果表', '滑动求和数据表']

            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                # 按指定顺序保存主要工作表
                for sheet_name in sheet_order:
                    if sheet_name in all_dataframes:
                        df = all_dataframes[sheet_name]
                        # Excel sheet名称限制为31个字符
                        safe_sheet_name = sheet_name[:31] if len(sheet_name) > 31 else sheet_name
                        df.to_excel(writer, sheet_name=safe_sheet_name, index=False)

                        # 调整列宽
                        self._adjust_column_width(writer, safe_sheet_name, df)

                # 保存其他工作表(如暴雨场次统计表)
                for sheet_name, df in all_dataframes.items():
                    if sheet_name not in sheet_order:
                        safe_sheet_name = sheet_name[:31] if len(sheet_name) > 31 else sheet_name
                        df.to_excel(writer, sheet_name=safe_sheet_name, index=False)

                        # 调整列宽
                        self._adjust_column_width(writer, safe_sheet_name, df)

  
            logger.info(f"  保存: {output_file.name} (包含 {len(all_dataframes)} 个工作表)")
        else:
            # 如果是CSV格式，分别保存
            for sheet_name, df in all_dataframes.items():
                output_file = self.output_dir / f'{sheet_name}.{self.table_format}'
                df.to_csv(output_file, index=False, encoding='utf-8-sig')
                logger.info(f"  保存: {output_file.name}")

    
    def _adjust_column_width(self, writer, sheet_name, df):
        """
        自动调整Excel列宽

        Parameters:
        -----------
        writer : pd.ExcelWriter
            Excel写入器
        sheet_name : str
            工作表名称
        df : pd.DataFrame
            数据框
        """
        worksheet = writer.sheets[sheet_name]

        # 为每列设置合适的宽度
        for column_idx, column in enumerate(df.columns, 1):  # openpyxl使用1-based索引
            # 获取列名
            column_name = str(column)

            # 根据列名确定合适的宽度
            if '开始时间' in column_name or '结束时间' in column_name:
                # 完整时间列（包含日期时间）
                width = 20
            elif '时间' in column_name and '中心' in column_name:
                # 中心时间列
                width = 18
            elif '时间' in column_name and not '中心' in column_name and not '开始' in column_name and not '结束' in column_name:
                # 普通时间列
                width = 18
            elif '雨量' in column_name:
                if 'mm' in column_name:
                    # 带单位的雨量列
                    width = 14
                elif '累计' in column_name:
                    # 累计雨量列
                    width = 14
                else:
                    # 其他雨量相关列
                    width = 12
            elif '偏差' in column_name:
                if 'mm' in column_name:
                    # 偏差(mm)列
                    width = 12
                elif '%' in column_name:
                    # 偏差(%)列
                    width = 12
                else:
                    # 其他偏差列
                    width = 10
            elif '排名' in column_name:
                # 排名列
                width = 10
            elif '历时' in column_name and '小时' in column_name:
                # 历时列
                width = 12
            elif '频率P' in column_name:
                # 频率列
                width = 12
            elif '重现期T' in column_name:
                # 重现期列
                width = 12
            elif '场次序号' in column_name:
                # 场次序号列
                width = 12
            elif '强度' in column_name:
                if '平均' in column_name:
                    # 平均强度列
                    width = 14
                elif '最大' in column_name:
                    # 最大强度相关列
                    width = 12
                else:
                    # 其他强度列
                    width = 10
            elif '雨量' in column_name:
                # 雨量列（重复检查，确保覆盖）
                width = 14
            elif '持续时间' in column_name:
                # 持续时间列
                width = 12
            elif '设计雨量' in column_name:
                # 设计雨量列
                width = 14
            elif '降雨' in column_name and 'mm/h' in column_name:
                # 降雨强度列
                width = 14
            elif '累积雨量' in column_name and 'mm' in column_name:
                # 累积雨量列
                width = 16
            elif '均值' in column_name and 'mm' in column_name:
                # 均值列
                width = 12
            elif column_name in ['Cv', 'Cs']:
                # 变差系数和偏态系数列
                width = 10
            elif '标准差' in column_name and 'mm' in column_name:
                # 标准差列
                width = 12
            elif '拟合检验' in column_name and 'R' in column_name:
                # 拟合检验R列
                width = 12
            elif 'RMSE' in column_name and '%' in column_name:
                # RMSE百分比列
                width = 12
            elif '年数' in column_name or '场次数' in column_name:
                # 样本数量列
                width = 12
            elif 'mm' in column_name:
                # 带单位的数值列
                width = 12
            elif '%' in column_name:
                # 百分比列
                width = 12
            else:
                # 默认宽度：根据列名长度或内容长度计算
                # 计算列名长度
                header_length = len(column_name)

                # 计算数据内容的最大长度
                if not df.empty:
                    # 获取该列的数据，转换为字符串并计算最大长度
                    max_content_length = max(
                        len(str(value)) for value in df[column]
                    )
                else:
                    max_content_length = 0

                # 取列名和内容的最大长度，为表头添加额外缓冲
                content_max = max(header_length, max_content_length)

                # 根据内容类型确定基础宽度，然后添加缓冲
                if '时间' in column_name:
                    # 时间列包含日期时间，需要足够空间
                    width = content_max + 4
                else:
                    # 其他数值类列
                    width = content_max + 3

                width = min(width, 60)  # 增加最大宽度限制
                width = max(width, 10)  # 提高最小宽度限制

            # 设置列宽
            column_letter = get_column_letter(column_idx)
            worksheet.column_dimensions[column_letter].width = width

    def plot_frequency_curves(self, analyzer, design_results):
        """
        绘制所有图件

        Parameters:
        -----------
        analyzer : FrequencyAnalyzer
            频率分析器对象
        design_results : list of dict
            设计暴雨结果
        """
        if not self.save_figures:
            logger.info("跳过图件绘制(配置已禁用)")
            return

        logger.info("绘制图件...")

        # 1. 频率曲线图(所有历时)
        output_file = self.output_dir / f'频率曲线图.{self.figure_format}'
        plot_frequency_curve(analyzer, design_results, output_file)

        # 2. 设计值对比图
        output_file = self.output_dir / f'设计值对比图.{self.figure_format}'
        plot_comparison_chart(design_results, output_file)

        # 3. 各历时趋势图 (仅当有场次数据时)
        if hasattr(analyzer, 'rainfall_events') and analyzer.rainfall_events:
            for duration, rainfall_event in analyzer.rainfall_events.items():
                output_file = self.output_dir / f'场次暴雨趋势图_{duration}h.{self.figure_format}'
                # 需要为RainfallEvent对象创建兼容的数据结构
                plot_trend_chart(rainfall_event, output_file)

    def generate_report(self, analyzer, design_results, config):
        """
        生成技术报告

        Parameters:
        -----------
        analyzer : FrequencyAnalyzer
            频率分析器对象
        design_results : list of dict
            设计暴雨结果
        config : dict
            配置信息
        """
        logger.info("生成技术报告...")

        report_file = self.output_dir / 'analysis_report.md'

        with open(report_file, 'w', encoding='utf-8') as f:
            # 标题
            f.write("# 暴雨频率分析技术报告\n\n")
            f.write("---\n\n")

            # 1. 项目概况
            f.write("## 1. 项目概况\n\n")
            metadata = analyzer.rainfall_data.metadata
            f.write(f"- **数据来源**: {metadata['source_file']}\n")
            f.write(f"- **数据时段**: {metadata['start_time']} ~ {metadata['end_time']}\n")
            f.write(f"- **记录总数**: {metadata['total_records']} 条\n")
            # 计算有效场次数
            total_events = sum(len(event.events) for event in analyzer.rainfall_events.values())
            f.write(f"- **识别场次总数**: {total_events} 个\n")
            f.write(f"- **分析历时**: {', '.join([f'{d}h' for d in analyzer.durations])}\n\n")

            # 2. 数据质量评估
            f.write("## 2. 数据质量评估\n\n")
            quality = analyzer.rainfall_data.quality_report
            f.write(f"- **缺测时段数**: {quality.get('missing_segments', 0)} 个\n")
            f.write(f"- **缺测总时长**: {quality.get('total_missing_hours', 0):.1f} 小时\n")
            f.write(f"- **缺测率**: {quality.get('missing_rate', 0)*100:.2f}%\n")
            f.write(f"- **异常值数量**: {quality.get('outliers_count', 0)} 个\n\n")

            # 3. 统计参数
            f.write("## 3. 统计参数\n\n")
            f.write("| 历时 | 场次数 | 均值(mm) | 标准差(mm) | Cv | Cs | 拟合检验R | RMSE(%) |\n")
            f.write("|------|--------|----------|------------|-----|-----|-----------|----------|\n")

            for duration in analyzer.durations:
                if duration not in analyzer.distributions:
                    continue

                dist = analyzer.distributions[duration]
                gof = dist.goodness_of_fit

                # 根据数据源获取样本信息
                if hasattr(analyzer, 'rainfall_events') and analyzer.rainfall_events and duration in analyzer.rainfall_events:
                    # 使用场次数据
                    rainfall_event = analyzer.rainfall_events[duration]
                    sample_count = len(rainfall_event.events)
                    sample_type = "场次"
                elif hasattr(analyzer, 'sliding_windows') and analyzer.sliding_windows and duration in analyzer.sliding_windows:
                    # 使用年最大值数据
                    sliding_data = analyzer.sliding_windows[duration]
                    sample_count = len(sliding_data.values)
                    sample_type = "年"
                else:
                    # 如果都没有，跳过
                    continue

                f.write(
                    f"| {duration}h | {sample_count} ({sample_type}) | "
                    f"{dist.mean:.1f} | {dist.std:.1f} | "
                    f"{dist.cv:.3f} | {dist.cs:.3f} | "
                    f"{gof['R']:.3f} | {gof['RMSE_percent']:.1f}% |\n"
                )

            f.write("\n")

            # 4. 设计暴雨成果
            f.write("## 4. 设计暴雨成果\n\n")
            f.write("| 历时 | 频率P(%) | 重现期T(年) | 设计雨量(mm) |\n")
            f.write("|------|----------|-------------|--------------|\n")

            for result in design_results:
                f.write(
                    f"| {result['duration']}h | "
                    f"{result['frequency_P']*100:.1f} | "
                    f"{result['return_period_T']:.0f} | "
                    f"{result['design_value']:.1f} |\n"
                )

            f.write("\n")

            # 5. 质量评价
            f.write("## 5. 拟合质量评价\n\n")

            all_passed = True
            for duration, dist in analyzer.distributions.items():
                gof = dist.goodness_of_fit
                R_threshold = config['distribution']['goodness_threshold']['R_min']
                RMSE_threshold = config['distribution']['goodness_threshold']['RMSE_percent_max']

                status = "✅ 优秀" if gof['R'] >= 0.99 and gof['RMSE_percent'] < 5 else \
                         "✅ 合格" if gof['R'] >= R_threshold and gof['RMSE_percent'] < RMSE_threshold else \
                         "❌ 不合格"

                f.write(f"- **{duration}h 历时**: {status}\n")
                f.write(f"  - 相关系数 R = {gof['R']:.3f}\n")
                f.write(f"  - 均方根误差 RMSE = {gof['RMSE_percent']:.1f}%\n\n")

                if status == "❌ 不合格":
                    all_passed = False

            if all_passed:
                f.write("**总体评价**: ✅ 所有历时拟合检验通过,分析结果可靠。\n\n")
            else:
                f.write("**总体评价**: ⚠️ 部分历时拟合检验未通过,建议进一步检查数据或调整参数。\n\n")

            # 6. 附注
            f.write("## 6. 附注\n\n")
            f.write("- 本分析采用场次暴雨排频方法，基于滑动窗口累计降雨量\n")
            f.write("- 频率分析采用P-III型分布进行频率分析\n")
            f.write(f"- 偏态系数Cs采用经验关系: Cs = {config['analysis']['cs_cv_ratio']} × Cv\n")
            f.write("- 经验频率采用Weibull公式: P = m/(n+1)\n")
            f.write("- 设计值计算公式: X_p = X̄ × (1 + Cv × Φ_p)\n\n")

            f.write("---\n")
            f.write(f"**报告生成时间**: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        logger.info(f"✅ 技术报告已保存: {report_file}")

  