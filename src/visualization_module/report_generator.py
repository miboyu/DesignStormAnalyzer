#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
成果报告生成器
"""

import pandas as pd
from pathlib import Path
import logging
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

        # 1. 暴雨场次统计表
        for duration, rainfall_event in analyzer.rainfall_events.items():
            # 提取场次信息
            events_data = []
            for i, event in enumerate(rainfall_event.events):
                events_data.append({
                    '场次序号': i + 1,
                    f'{duration}小时累计雨量(mm)': event['cumulative_rainfall'],
                    '最大雨量(mm)': event['max_rainfall'],
                    '平均强度(mm/h)': event['avg_intensity'],
                    '持续时间(h)': event['duration_hours'],
                    '开始时间': event['start_time'].strftime('%Y-%m-%d %H:%M'),
                    '结束时间': event['end_time'].strftime('%Y-%m-%d %H:%M')
                })

            df = pd.DataFrame(events_data)

            output_file = self.output_dir / f'暴雨场次统计表_{duration}h.{self.table_format}'
            if self.table_format == 'xlsx':
                df.to_excel(output_file, index=False)
            else:
                df.to_csv(output_file, index=False, encoding='utf-8-sig')

            logger.info(f"  保存: {output_file.name}")

        # 2. 统计参数表
        params_data = []
        for duration, dist in analyzer.distributions.items():
            rainfall_event = analyzer.rainfall_events[duration]
            params_data.append({
                '历时(小时)': duration,
                '场次数': len(rainfall_event.events),
                '均值(mm)': f"{dist.mean:.2f}",
                '标准差(mm)': f"{dist.std:.2f}",
                'Cv': f"{dist.cv:.3f}",
                'Cs': f"{dist.cs:.3f}",
                '拟合检验R': f"{dist.goodness_of_fit['R']:.3f}",
                'RMSE(mm)': f"{dist.goodness_of_fit['RMSE']:.2f}",
                'RMSE(%)': f"{dist.goodness_of_fit['RMSE_percent']:.1f}",
                'NSE': f"{dist.goodness_of_fit.get('NSE', 0):.3f}"
            })

        df_params = pd.DataFrame(params_data)
        output_file = self.output_dir / f'统计参数表.{self.table_format}'
        if self.table_format == 'xlsx':
            df_params.to_excel(output_file, index=False)
        else:
            df_params.to_csv(output_file, index=False, encoding='utf-8-sig')

        logger.info(f"  保存: {output_file.name}")

        # 3. 设计暴雨成果表(核心成果)
        design_data = []
        for result in design_results:
            closest = result.get('closest_event')
            row = {
                '历时(小时)': result['duration'],
                '频率P(%)': f"{result['frequency_P']*100:.1f}",
                '重现期T(年)': f"{result['return_period_T']:.0f}",
                '设计雨量(mm)': f"{result['design_value']:.1f}",
                '历史最接近场次': f"第{closest['event_index']+1}场" if closest else '',
                '历史极值雨量(mm)': f"{closest['cumulative_rainfall']:.1f}" if closest else '',
                '历史极值起始时间': closest['start_time'].strftime('%Y-%m-%d %H:%M') if closest and closest.get('start_time') else '',
                '偏差(%)': f"{closest['diff_percent']:+.1f}" if closest else '',
            }
            design_data.append(row)

        df_design = pd.DataFrame(design_data)
        output_file = self.output_dir / f'设计暴雨成果表.{self.table_format}'
        if self.table_format == 'xlsx':
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                df_design.to_excel(writer, sheet_name='设计暴雨', index=False)
                df_params.to_excel(writer, sheet_name='统计参数', index=False)
        else:
            df_design.to_csv(output_file, index=False, encoding='utf-8-sig')

        logger.info(f"  保存: {output_file.name}")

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

        # 3. 各历时趋势图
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
                rainfall_event = analyzer.rainfall_events[duration]
                gof = dist.goodness_of_fit

                f.write(
                    f"| {duration}h | {len(rainfall_event.events)} | "
                    f"{dist.mean:.1f} | {dist.std:.1f} | "
                    f"{dist.cv:.3f} | {dist.cs:.3f} | "
                    f"{gof['R']:.3f} | {gof['RMSE_percent']:.1f}% |\n"
                )

            f.write("\n")

            # 4. 设计暴雨成果
            f.write("## 4. 设计暴雨成果\n\n")
            f.write("| 历时 | 频率P(%) | 重现期T(年) | 设计雨量(mm) | 历史最接近场次 | 历史极值起始时间 | 偏差(%) |\n")
            f.write("|------|----------|-------------|--------------|----------------|------------------|----------|\n")

            for result in design_results:
                closest = result.get('closest_event')
                # 计算历史最接近场次
                if closest:
                    event_text = f"第{closest['event_index']+1}场"
                    start_time_text = closest['start_time'].strftime('%Y-%m-%d %H:%M') if closest.get('start_time') else '-'
                    diff_percent_text = f"{closest['diff_percent']:+.1f}"
                else:
                    event_text = '-'
                    start_time_text = '-'
                    diff_percent_text = '-'

                f.write(
                    f"| {result['duration']}h | "
                    f"{result['frequency_P']*100:.1f} | "
                    f"{result['return_period_T']:.0f} | "
                    f"{result['design_value']:.1f} | "
                    f"{event_text} | "
                    f"{start_time_text} | "
                    f"{diff_percent_text} |\n"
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
