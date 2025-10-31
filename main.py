#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
基于逐小时降雨数据的场次暴雨频率分析算法
主控程序

Usage:
    python main.py <excel_file_path> [--sheet <sheet_name>] [--config <config_file>]

nxample:
    python main.py rainfall_data.xlsx --sheet "降雨数据" --config config.yaml
"""

import sys
import argparse
import logging
from pathlib import Path
import yaml

from src.data_module.loader import RainfallSeries
from src.extraction_module.rainfall_event_analysis import FrequencyAnalyzer
from src.visualization_module.report_generator import OutputManager


def setup_logging(output_dir):
    """设置日志系统"""
    log_file = output_dir / "analysis.log"
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger(__name__)


def load_config(config_file):
    """加载配置文件"""
    if config_file and Path(config_file).exists():
        with open(config_file, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    else:
        # 返回默认配置
        return {
            'data': {
                'time_column': 0,  # 第一列
                'value_column': 1,  # 第二列
            },
            'quality_control': {
                'missing_threshold': 0.10,
                'outlier_method': '3sigma',
                'interpolation': 'linear',
            },
            'water_year': {
                'start_month': 1,
                'start_day': 1,
            },
            'analysis': {
                'durations': [24, 72, 168],  # 1日、3日、7日
                'design_frequencies': [0.01, 0.02, 0.05, 0.10],
                'cs_cv_ratio': 3.5,
            },
            'distribution': {
                'type': 'pearson3',
                'parameter_method': 'moments',
                'goodness_threshold': {
                    'R_min': 0.98,
                    'RMSE_percent_max': 10.0,
                },
            },
            'output': {
                'output_dir': './results',
                'save_figures': True,
                'figure_format': 'png',
                'save_tables': True,
                'table_format': 'xlsx',
                'generate_report': True,
            }
        }


def main():
    """主控程序流程"""

    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description='基于逐小时降雨数据的场次暴雨频率分析算法'
    )
    parser.add_argument('excel_file', type=str, help='Excel文件路径')
    parser.add_argument('--sheet', type=str, default=None,
                       help='Sheet名称(默认使用第一个sheet)')
    parser.add_argument('--config', type=str, default=None,
                       help='配置文件路径(YAML格式)')
    parser.add_argument('--output', type=str, default='./results',
                       help='输出目录路径')

    args = parser.parse_args()

    # 检查输入文件
    if not Path(args.excel_file).exists():
        print(f"错误: 文件 '{args.excel_file}' 不存在!")
        sys.exit(1)

    # 加载配置
    config = load_config(args.config)

    # 设置输出目录
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    config['output']['output_dir'] = str(output_dir)

    # 设置日志
    logger = setup_logging(output_dir)
    logger.info("="*80)
    logger.info("开始暴雨频率分析")
    logger.info("="*80)
    logger.info(f"输入文件: {args.excel_file}")
    logger.info(f"Sheet名称: {args.sheet if args.sheet else '第一个sheet'}")
    logger.info(f"输出目录: {output_dir}")

    try:
        # 1. 数据预处理
        logger.info("\n" + "="*80)
        logger.info("阶段1: 数据预处理与质量控制")
        logger.info("="*80)

        rainfall_data = RainfallSeries()
        rainfall_data.load_from_file(
            args.excel_file,
            sheet_name=args.sheet,
            time_column=config['data']['time_column'],
            value_column=config['data']['value_column']
        )

        logger.info(f"成功加载数据: {len(rainfall_data.timestamps)} 条记录")

        # 数据质量检查
        rainfall_data.check_continuity()
        rainfall_data.detect_outliers(
            method=config['quality_control']['outlier_method']
        )
        rainfall_data.interpolate_missing(
            method=config['quality_control']['interpolation']
        )

        # 按水文年度分割
        water_years = rainfall_data.split_by_water_year(
            start_month=config['water_year']['start_month'],
            start_day=config['water_year']['start_day'],
            missing_threshold=config['quality_control']['missing_threshold']
        )

        logger.info(f"有效水文年度数: {len(water_years)} 年")

        if len(water_years) < 30:
            logger.warning("⚠️ 警告: 样本容量不足30年,频率分析精度可能降低!")

        # 2. 暴雨场次提取
        logger.info("\n" + "="*80)
        logger.info("阶段2: 滑动窗口暴雨场次提取")
        logger.info("="*80)

        analyzer = FrequencyAnalyzer(
            rainfall_data,
            durations=config['analysis']['durations']
        )

        analyzer.extract_annual_maximum(
            water_year_start=(
                config['water_year']['start_month'],
                config['water_year']['start_day']
            )
        )

        for duration in config['analysis']['durations']:
            logger.info(f"{duration}小时场次暴雨提取完成")

        # 3. 频率分析
        logger.info("\n" + "="*80)
        logger.info("阶段3: P-III型分布频率分析")
        logger.info("="*80)

        analyzer.fit_distributions(
            cs_cv_ratio=config['analysis']['cs_cv_ratio'],
            method=config['distribution']['parameter_method']
        )

        # 拟合检验
        all_passed = True
        for duration, dist in analyzer.distributions.items():
            gof = dist.goodness_of_fit
            logger.info(
                f"{duration}h拟合检验: R={gof['R']:.3f}, "
                f"RMSE={gof['RMSE_percent']:.1f}%"
            )

            if gof['R'] < config['distribution']['goodness_threshold']['R_min']:
                logger.warning(f"⚠️ {duration}h拟合检验未通过(R值不足)!")
                all_passed = False

            if gof['RMSE_percent'] > config['distribution']['goodness_threshold']['RMSE_percent_max']:
                logger.warning(f"⚠️ {duration}h拟合检验未通过(RMSE过大)!")
                all_passed = False

        if all_passed:
            logger.info("✅ 所有历时拟合检验通过")

        # 4. 设计值计算
        logger.info("\n" + "="*80)
        logger.info("阶段4: 设计暴雨值推求")
        logger.info("="*80)

        design_results = analyzer.calculate_design_values(
            P_list=config['analysis']['design_frequencies']
        )

        logger.info(f"设计暴雨值计算完成,共 {len(design_results)} 组结果")

        # 5. 成果输出
        logger.info("\n" + "="*80)
        logger.info("阶段5: 成果输出")
        logger.info("="*80)

        output_manager = OutputManager(config['output'])

        # 保存表格
        if output_manager.save_tables_enabled:
            output_manager.save_tables(analyzer, design_results)
            logger.info("✅ 成果表格已保存")

        # 绘制图件
        if config['output']['save_figures']:
            output_manager.plot_frequency_curves(analyzer, design_results)
            logger.info("✅ 频率曲线图已保存")

        # 生成报告
        if config['output']['generate_report']:
            output_manager.generate_report(analyzer, design_results, config)
            logger.info("✅ 技术报告已生成")

        logger.info("\n" + "="*80)
        logger.info("分析完成!")
        logger.info("="*80)
        logger.info(f"所有成果已保存至: {output_dir}")

    except Exception as e:
        logger.error(f"❌ 分析过程中发生错误: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
