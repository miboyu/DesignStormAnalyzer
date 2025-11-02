#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
频率曲线绘制
"""

import numpy as np
import matplotlib.pyplot as plt
import logging
from pathlib import Path
from .font_config import setup_chinese_font

logger = logging.getLogger(__name__)

# 初始化字体设置
setup_chinese_font()


def _plot_frequency_curve_base(ax, analyzer, design_results, durations, is_log_scale=True):
    """
    绘制频率曲线的基础函数

    Parameters:
    -----------
    ax : matplotlib.axes.Axes
        坐标轴对象
    analyzer : FrequencyAnalyzer
        频率分析器对象
    design_results : list of dict
        设计暴雨结果
    durations : list
        要绘制的历时列表
    is_log_scale : bool
        是否使用对数坐标系
    """
    # 颜色和标记
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
    markers = ['o', 's', '^', 'D', 'v']

    for i, duration in enumerate(durations):
        if duration not in analyzer.distributions:
            logger.warning(f"⚠️ {duration}h 历时无分布数据,跳过")
            continue

        dist = analyzer.distributions[duration]

        # 根据数据源获取经验频率点据
        if hasattr(analyzer, 'rainfall_events') and analyzer.rainfall_events and duration in analyzer.rainfall_events:
            # 使用场次数据
            rainfall_event = analyzer.rainfall_events[duration]
            empirical_freq = rainfall_event.calculate_empirical_freq()
            empirical_values = rainfall_event.values  # 已经降序排列
            data_type = "场次"
        elif hasattr(analyzer, 'sliding_windows') and analyzer.sliding_windows and duration in analyzer.sliding_windows:
            # 使用年最大值数据
            sliding_data = analyzer.sliding_windows[duration]
            empirical_freq = sliding_data.calculate_empirical_freq()
            empirical_values = sliding_data.values  # 已经降序排列
            data_type = "年最大值"
        else:
            logger.warning(f"⚠️ {duration}h 历时无经验数据,跳过")
            continue

        # 转换为百分比
        empirical_P_percent = empirical_freq * 100

        # 绘制经验点
        ax.scatter(
            empirical_P_percent, empirical_values,
            c=colors[i % len(colors)],
            marker=markers[i % len(markers)],
            s=60, alpha=0.7,
            label=f'{duration}h 实测',
            zorder=3
        )

        # 理论频率曲线(密集采样) - 扩展到更宽的频率范围
        P_theoretical = np.logspace(-4, -0.004, 500)  # 0.01% ~ 99%
        X_theoretical = []

        for P in P_theoretical:
            try:
                X_p = dist.quantile(P)
                X_theoretical.append(X_p)
            except:
                X_theoretical.append(np.nan)

        X_theoretical = np.array(X_theoretical)
        P_theoretical_percent = P_theoretical * 100

        # 绘制理论曲线
        ax.plot(
            P_theoretical_percent, X_theoretical,
            color=colors[i % len(colors)],
            linestyle='-', linewidth=2,
            label=f'{duration}h 理论',
            zorder=2
        )

        # 标注设计值 - 从design_results中动态获取设计频率
        design_P = sorted(set(result['frequency_P'] for result in design_results))
        for P in design_P:
            # 从design_results查找对应值
            result = next(
                (r for r in design_results
                 if r['duration'] == duration and r['frequency_P'] == P),
                None
            )

            if result:
                X_p = result['design_value']
                P_percent = P * 100

                # 标注点
                ax.scatter(
                    [P_percent], [X_p],
                    marker='*', s=200,
                    c=colors[i % len(colors)],
                    edgecolors='black', linewidths=1,
                    zorder=4
                )

                # 标注文字
                ax.annotate(
                    f'{X_p:.1f}',
                    xy=(P_percent, X_p),
                    xytext=(5, 5), textcoords='offset points',
                    fontsize=9,
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7)
                )

    # 设置坐标轴
    if is_log_scale:
        ax.set_xscale('log')
        ax.set_xlabel('超越概率 P (%)', fontsize=12, fontweight='bold')
        ax.set_title('暴雨频率曲线图 (对数坐标)', fontsize=14, fontweight='bold', pad=20)
        # 设置x轴刻度(对数坐标) - 根据实际绘制的P-III曲线范围自动调整
        design_frequencies_percent = sorted(set(result['frequency_P']*100 for result in design_results))

        # 根据实际绘制的P-III曲线范围确定x轴范围
        if len(P_theoretical_percent) > 0:
            actual_min = np.min(P_theoretical_percent)
            actual_max = np.max(P_theoretical_percent)

            # 添加少量边距，但确保包含设计频率点
            x_min = min(actual_min * 0.8, min(design_frequencies_percent) * 0.5)
            x_max = max(actual_max * 1.2, max(design_frequencies_percent) * 1.5)
            x_max = min(x_max, 99.9)  # 限制最大值不超过99.9%
        else:
            # 回退到默认范围
            x_min = 0.001
            x_max = 99

        # 构建合理的刻度列表(百分比形式)
        standard_ticks = [0.001, 0.01, 0.1, 0.5, 1, 2, 5, 10, 20, 50, 80, 90, 95, 99]
        # 确保包含实际曲线范围和设计频率点
        relevant_ticks = [tick for tick in standard_ticks if x_min <= tick <= x_max]
        all_ticks = sorted(set(relevant_ticks + design_frequencies_percent))

        # 过滤到x轴范围内
        x_ticks = [tick for tick in all_ticks if x_min <= tick <= x_max]
        ax.set_xticks(x_ticks)
        ax.set_xticklabels([f'{tick:.3f}' if tick < 0.1 else f'{tick:.2f}' if tick < 1 else f'{tick:.0f}' for tick in x_ticks])
        ax.set_xlim([x_min, x_max])
        # 设置网格(对数坐标)
        ax.grid(True, which='both', linestyle='--', alpha=0.5)
    else:
        # 均匀坐标设置
        ax.set_xlabel('超越概率 P (%)', fontsize=12, fontweight='bold')
        ax.set_title('暴雨频率曲线图 (均匀坐标)', fontsize=14, fontweight='bold', pad=20)
        # 设置x轴范围和刻度(均匀坐标) - 根据实际设计频率动态调整
        design_frequencies = sorted(set(result['frequency_P'] for result in design_results))

        # 构建合理的刻度列表
        standard_ticks = [0.1, 0.5, 1, 2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 99, 100]
        all_ticks = sorted(set(standard_ticks + [d*100 for d in design_frequencies]))

        # 过滤到合理的范围内
        x_ticks = [tick for tick in all_ticks if 0 <= tick <= 100]
        ax.set_xticks(x_ticks)
        ax.set_xticklabels([f'{tick:.1f}' if tick < 1 else f'{tick:.0f}' for tick in x_ticks])
        ax.set_xlim([0, 100])
        # 设置网格(均匀坐标)
        ax.grid(True, linestyle='--', alpha=0.5)

    ax.set_ylabel('降雨量 (mm)', fontsize=12, fontweight='bold')

    # 设置图例
    ax.legend(loc='best', fontsize=10, framealpha=0.9)

    # 调整布局
    plt.tight_layout()


def plot_comparison_chart(design_results, output_path):
    """
    绘制不同历时设计值对比柱状图

    Parameters:
    -----------
    design_results : list of dict
        设计暴雨结果
    output_path : str or Path
        输出文件路径
    """
    logger.info(f"绘制设计值对比图...")

    # 提取数据
    data_dict = {}  # {duration: {T: X_p}}

    for result in design_results:
        duration = result['duration']
        T = result['return_period_T']
        X_p = result['design_value']

        if duration not in data_dict:
            data_dict[duration] = {}

        data_dict[duration][T] = X_p

    # 重现期列表
    T_list = sorted(set(result['return_period_T'] for result in design_results))
    durations = sorted(data_dict.keys())

    # 创建图形
    fig, ax = plt.subplots(figsize=(12, 6))

    # 柱状图参数
    x = np.arange(len(T_list))
    width = 0.25
    colors = ['#3498db', '#e74c3c', '#2ecc71', '#f39c12']

    # 绘制柱状图
    for i, duration in enumerate(durations):
        values = [data_dict[duration].get(T, 0) for T in T_list]
        offset = width * (i - len(durations)/2 + 0.5)
        ax.bar(
            x + offset, values,
            width, label=f'{duration}h',
            color=colors[i % len(colors)],
            alpha=0.8
        )

        # 标注数值
        for j, v in enumerate(values):
            if v > 0:
                ax.text(
                    x[j] + offset, v + max(values)*0.02,
                    f'{v:.1f}',
                    ha='center', va='bottom',
                    fontsize=9
                )

    # 设置坐标轴
    ax.set_xlabel('重现期 (年)', fontsize=12, fontweight='bold')
    ax.set_ylabel('设计雨量 (mm)', fontsize=12, fontweight='bold')
    ax.set_title('不同历时设计暴雨对比', fontsize=14, fontweight='bold', pad=20)
    ax.set_xticks(x)
    ax.set_xticklabels([f'{int(T)}年' for T in T_list])
    ax.legend(loc='upper left', fontsize=10)
    ax.grid(axis='y', linestyle='--', alpha=0.5)

    # 调整布局
    plt.tight_layout()

    # 保存图形
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()

    logger.info(f"✅ 设计值对比图已保存: {output_path}")


def plot_trend_chart(rainfall_event, output_path):
    """
    绘制历年场次暴雨趋势图

    Parameters:
    -----------
    rainfall_event : RainfallEvent
        暴雨场次对象
    output_path : str or Path
        输出文件路径
    """
    logger.info(f"绘制历年场次暴雨趋势图...")

    # 从场次中提取年份和降雨量数据
    years = []
    values = []

    for event in rainfall_event.events:
        year = event['start_time'].year
        years.append(year)
        values.append(event['cumulative_rainfall'])

    if len(years) == 0:
        logger.warning("⚠️ 无场次数据，跳过趋势图绘制")
        return

    fig, ax = plt.subplots(figsize=(14, 6))

    # 绘制折线图
    ax.plot(
        years, values,
        marker='o', markersize=5, linewidth=1.5,
        color='#3498db', label='场次累计雨量'
    )

    # 均值线
    mean_value = np.mean(values)
    ax.axhline(
        y=mean_value, color='red', linestyle='--',
        linewidth=2, label=f'均值 ({mean_value:.1f} mm)'
    )

    # 线性趋势线
    z = np.polyfit(years, values, 1)
    p = np.poly1d(z)
    ax.plot(
        years, p(years),
        color='green', linestyle=':', linewidth=2,
        label=f'趋势线 (斜率={z[0]:.2f})'
    )

    # 设置坐标轴
    ax.set_xlabel('年份', fontsize=12, fontweight='bold')
    ax.set_ylabel('累计降雨量 (mm)', fontsize=12, fontweight='bold')
    ax.set_title(
        f'{rainfall_event.duration}h 场次暴雨趋势图',
        fontsize=14, fontweight='bold', pad=20
    )
    ax.legend(loc='best', fontsize=10)
    ax.grid(True, linestyle='--', alpha=0.5)

    # 调整布局
    plt.tight_layout()

    # 保存图形
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()

    logger.info(f"✅ 趋势图已保存: {output_path}")


def plot_frequency_curve(analyzer, design_results, output_path):
    """
    绘制暴雨频率曲线图(对数坐标和均匀坐标两个版本)

    Parameters:
    -----------
    analyzer : FrequencyAnalyzer
        频率分析器对象
    design_results : list of dict
        设计暴雨结果
    output_path : str or Path
        输出文件路径
    """
    logger.info("绘制频率曲线图...")

    # 获取要绘制的历时
    durations = sorted(set(result['duration'] for result in design_results))

    # 获取文件路径信息
    output_path = Path(output_path)
    output_dir = output_path.parent
    base_name = output_path.stem
    extension = output_path.suffix

    # 1. 绘制对数坐标版本
    logger.info("绘制对数坐标频率曲线图...")
    fig_log, ax_log = plt.subplots(figsize=(12, 8))
    _plot_frequency_curve_base(ax_log, analyzer, design_results, durations, is_log_scale=True)

    # 保存对数坐标版本（直接使用默认文件名）
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig_log)
    logger.info(f"✅ 对数坐标频率曲线图已保存: {output_path}")

    # 2. 绘制均匀坐标版本
    logger.info("绘制均匀坐标频率曲线图...")
    fig_linear, ax_linear = plt.subplots(figsize=(12, 8))
    _plot_frequency_curve_base(ax_linear, analyzer, design_results, durations, is_log_scale=False)

    # 保存均匀坐标版本
    linear_path = output_dir / f'{base_name}_均匀坐标{extension}'
    plt.savefig(linear_path, dpi=300, bbox_inches='tight')
    plt.close(fig_linear)
    logger.info(f"✅ 均匀坐标频率曲线图已保存: {linear_path}")

    