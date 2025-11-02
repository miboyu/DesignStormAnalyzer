#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
基于逐小时降雨数据的场次暴雨频率分析算法
主控程序

Usage:
    python main.py <excel_file_path> [--sheet <sheet_name>] [--config <config_file>]

Example:
    python main.py rainfall_data.xlsx --sheet "降雨数据" --config config.yaml
"""

import sys
import os
import argparse
import logging
from pathlib import Path
from typing import Dict, Any, Optional
import yaml

from src.data_module.loader import RainfallSeries
from src.extraction_module.rainfall_event_analysis import FrequencyAnalyzer
from src.visualization_module.report_generator import OutputManager


def setup_logging(output_dir: Path, config: Dict[str, Any]) -> logging.Logger:
    """
    设置日志系统

    Parameters:
    -----------
    output_dir : Path
        输出目录路径
    config : Dict[str, Any]
        日志配置，包含level和format

    Returns:
    --------
    logging.Logger
        配置好的logger实例
    """
    log_file = output_dir / "analysis.log"

    # 获取日志级别
    level_str = config.get('level', 'INFO')
    log_level = getattr(logging, level_str.upper(), logging.INFO)

    # 获取日志格式
    log_format = config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    logging.basicConfig(
        level=log_level,
        format=log_format,
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger(__name__)


def load_config(config_file: Optional[str]) -> Dict[str, Any]:
    """
    加载配置文件

    Parameters:
    -----------
    config_file : Optional[str]
        配置文件路径，如果为None或不存在，返回默认配置

    Returns:
    --------
    Dict[str, Any]
        配置字典
    """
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
                'extreme_threshold': 200.0,
            },
            'water_year': {
                'start_month': 1,
                'start_day': 1,
            },
            'analysis': {
                'durations': [24, 72, 168],  # 1日、3日、7日
                'design_frequencies': [0.01, 0.02, 0.05, 0.10],
                'cs_cv_ratio': 3.5,
                'frequency_method': 'annual_max',  # 排频方法: 'event_max' 或 'annual_max'
                'distribution_params': None,  # 手动设置分布参数（可选）
            },
            'distribution': {
                'type': 'pearson3',
                'parameter_method': 'moments',
                'goodness_threshold': {
                    'R_min': 0.98,
                    'RMSE_percent_max': 10.0,
                },
            },
            'logging': {
                'level': 'INFO',
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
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


def validate_config(config: Dict[str, Any]) -> None:
    """
    验证配置文件有效性

    Parameters:
    -----------
    config : Dict[str, Any]
        配置字典

    Raises:
    -------
    ValueError
        当配置无效时抛出异常
    """
    errors = []

    # 验证数据配置
    data_config = config.get('data', {})
    if not isinstance(data_config.get('time_column'), int) or data_config['time_column'] < 0:
        errors.append("data.time_column 必须是非负整数")
    if not isinstance(data_config.get('value_column'), int) or data_config['value_column'] < 0:
        errors.append("data.value_column 必须是非负整数")

    # 验证质量控制配置
    qc_config = config.get('quality_control', {})
    missing_threshold = qc_config.get('missing_threshold')
    if missing_threshold is None or not (0 <= missing_threshold <= 1):
        errors.append("quality_control.missing_threshold 必须在0-1之间")

    extreme_threshold = qc_config.get('extreme_threshold')
    if extreme_threshold is None or not (0 < extreme_threshold):
        errors.append("quality_control.extreme_threshold 必须大于0")

    outlier_method = qc_config.get('outlier_method')
    valid_methods = ['3sigma', 'iqr', 'isolation', 'all']
    if outlier_method not in valid_methods:
        errors.append(f"quality_control.outlier_method 必须是以下之一: {valid_methods}")

    # 验证分析配置
    analysis_config = config.get('analysis', {})
    durations = analysis_config.get('durations', [])
    if not durations or not isinstance(durations, list) or not all(isinstance(d, (int, float)) and d > 0 for d in durations):
        errors.append("analysis.durations 必须是正数列表")

    design_frequencies = analysis_config.get('design_frequencies', [])
    if not design_frequencies or not isinstance(design_frequencies, list) or not all(isinstance(f, (int, float)) and 0 < f <= 1 for f in design_frequencies):
        errors.append("analysis.design_frequencies 必须是(0,1]范围内的数值列表")

    cs_cv_ratio = analysis_config.get('cs_cv_ratio')
    if cs_cv_ratio is None or not (0 < cs_cv_ratio):
        errors.append("analysis.cs_cv_ratio 必须大于0")

    # 验证分布配置
    dist_config = config.get('distribution', {})
    goodness_config = dist_config.get('goodness_threshold', {})
    r_min = goodness_config.get('R_min')
    if r_min is None or not (-1 <= r_min <= 1):
        errors.append("distribution.goodness_threshold.R_min 必须在-1到1之间")

    rmse_max = goodness_config.get('RMSE_percent_max')
    if rmse_max is None or not (0 <= rmse_max):
        errors.append("distribution.goodness_threshold.RMSE_percent_max 必须是非负数")

    # 验证日志配置
    logging_config = config.get('logging', {})
    log_level = logging_config.get('level', 'INFO')
    valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
    if log_level not in valid_levels:
        errors.append(f"logging.level 必须是以下之一: {valid_levels}")

    # 验证输出配置
    output_config = config.get('output', {})
    figure_format = output_config.get('figure_format')
    valid_formats = ['png', 'jpg', 'jpeg', 'pdf', 'svg']
    if figure_format not in valid_formats:
        errors.append(f"output.figure_format 必须是以下之一: {valid_formats}")

    table_format = output_config.get('table_format')
    valid_table_formats = ['xlsx', 'csv']
    if table_format not in valid_table_formats:
        errors.append(f"output.table_format 必须是以下之一: {valid_table_formats}")

    # 如果有错误，抛出异常
    if errors:
        error_msg = "配置验证失败:\n" + "\n".join(f"  - {error}" for error in errors)
        raise ValueError(error_msg)


def main() -> None:
    """
    主控程序流程

    执行暴雨频率分析的主要流程：
    1. 解析命令行参数
    2. 加载配置文件
    3. 加载和预处理数据
    4. 执行频率分析
    5. 输出结果
    """

    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description='基于逐小时降雨数据的场次暴雨频率分析算法'
    )
    parser.add_argument('excel_file', type=str, help='Excel文件路径')
    parser.add_argument('--sheet', type=str, default=None,
                       help='Sheet名称(默认使用第一个sheet)')
    parser.add_argument('--config', type=str, default='config.yaml',
                       help='配置文件路径(YAML格式)')
    parser.add_argument('--output', type=str, default='./results',
                       help='输出目录路径')

    args = parser.parse_args()

    # 检查输入文件
    file_path = Path(args.excel_file)
    if not file_path.exists():
        print(f"错误: 文件 '{args.excel_file}' 不存在!")
        sys.exit(1)

    if not file_path.is_file():
        print(f"错误: '{args.excel_file}' 不是一个有效的文件!")
        sys.exit(1)

    if not os.access(file_path, os.R_OK):
        print(f"错误: 没有权限读取文件 '{args.excel_file}'!")
        sys.exit(1)

    # 加载配置
    config = load_config(args.config)

    # 验证配置
    validate_config(config)

    # 设置输出目录
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    config['output']['output_dir'] = str(output_dir)

    # 设置日志
    logger = setup_logging(output_dir, config['logging'])
    logger.info("="*80)
    logger.info("开始暴雨频率分析")
    logger.info("="*80)
    logger.info(f"输入文件: {args.excel_file}")
    logger.info(f"Sheet名称: {args.sheet if args.sheet else '第一个sheet'}")
    logger.info(f"输出目录: {output_dir}")

    # 调试：打印配置信息
    logger.info(f"设计频率配置: {config['analysis']['design_frequencies']}")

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
            method=config['quality_control']['outlier_method'],
            extreme_threshold=config['quality_control']['extreme_threshold']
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

        # 获取排频方法和分布参数配置
        frequency_method = config['analysis'].get('frequency_method', 'annual_max')
        distribution_params = config['analysis'].get('distribution_params', None)

        # 2. 数据提取（根据排频方法选择）
        logger.info("\n" + "="*80)
        logger.info("阶段2: 数据提取")
        logger.info("="*80)

        analyzer = FrequencyAnalyzer(
            rainfall_data,
            durations=config['analysis']['durations']
        )

        logger.info(f"排频方法: {frequency_method}")
        if frequency_method == 'annual_max':
            logger.info("使用年最大值排频方法 - 将提取各年滑动窗口最大值")
            analyzer.extract_annual_max_from_sliding_windows(
                water_year_start=(
                    config['water_year']['start_month'],
                    config['water_year']['start_day']
                )
            )

            for duration in config['analysis']['durations']:
                logger.info(f"{duration}小时年最大值提取完成")
        else:
            logger.info("使用场次最大值排频方法 - 将提取独立暴雨场次")
            analyzer.extract_event_max(
                water_year_start=(
                    config['water_year']['start_month'],
                    config['water_year']['start_day']
                )
            )

            for duration in config['analysis']['durations']:
                logger.info(f"{duration}小时场次最大值提取完成")

        # 3. 频率分析
        logger.info("\n" + "="*80)
        logger.info("阶段3: P-III型分布频率分析")
        logger.info("="*80)

        if distribution_params:
            logger.info("使用手动设置的分布参数")
            if 'duration_specific' in distribution_params:
                logger.info(f"按历时设置参数的历时: {list(distribution_params['duration_specific'].keys())}")
            else:
                manual_params = {k: v for k, v in distribution_params.items() if k in ['X', 'Cv', 'Cs']}
                if manual_params:
                    logger.info(f"统一设置参数: {manual_params}")
        else:
            logger.info("使用自动计算的分布参数")

        analyzer.fit_distributions(
            cs_cv_ratio=config['analysis']['cs_cv_ratio'],
            method=config['distribution']['parameter_method'],
            distribution_params=distribution_params,
            frequency_method=frequency_method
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
            P_list=config['analysis']['design_frequencies'],
            frequency_method=frequency_method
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
