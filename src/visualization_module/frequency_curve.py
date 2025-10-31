#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
频率曲线绘制
"""

import numpy as np
import matplotlib.pyplot as plt
import logging
from .font_config import setup_chinese_font

logger = logging.getLogger(__name__)

# 初始化字体设置
setup_chinese_font()


def plot_frequency_curve(analyzer, design_results, output_path, durations=None):
    """
    绘制频率曲线图

    Parameters:
    -----------
    analyzer : FrequencyAnalyzer
        频率分析器对象
    design_results : list of dict
        设计暴雨结果
    output_path : str or Path
        输出文件路径
    durations : list, optional
        要绘制的历时列表,默认全部
    """
    if durations is None:
        durations = analyzer.durations

    logger.info(f"绘制频率曲线图...")

    # 创建图形
    fig, ax = plt.subplots(figsize=(12, 8))

    # 颜色和标记
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
    markers = ['o', 's', '^', 'D', 'v']

    for i, duration in enumerate(durations):
        if duration not in analyzer.distributions:
            logger.warning(f"⚠️ {duration}h 历时无分布数据,跳过")
            continue

        dist = analyzer.distributions[duration]
        rainfall_event = analyzer.rainfall_events[duration]

        # 经验频率点据
        empirical_freq = rainfall_event.calculate_empirical_freq()
        empirical_values = rainfall_event.values  # 已经降序排列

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

        # 理论频率曲线(密集采样)
        P_theoretical = np.logspace(-4, -0.1, 500)  # 0.01% ~ 80%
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

        # 标注设计值
        design_P = [0.01, 0.02, 0.05, 0.10]  # 1%, 2%, 5%, 10%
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
    ax.set_xscale('log')
    ax.set_xlabel('超越概率 P (%)', fontsize=12, fontweight='bold')
    ax.set_ylabel('降雨量 (mm)', fontsize=12, fontweight='bold')
    ax.set_title('暴雨频率曲线图', fontsize=14, fontweight='bold', pad=20)

    # 设置网格
    ax.grid(True, which='both', linestyle='--', alpha=0.5)

    # 设置图例
    ax.legend(loc='best', fontsize=10, framealpha=0.9)

    # 设置x轴刻度
    ax.set_xticks([0.01, 0.1, 1, 2, 5, 10, 20, 50, 80])
    ax.set_xticklabels(['0.01', '0.1', '1', '2', '5', '10', '20', '50', '80'])
    ax.set_xlim([0.005, 100])

    # 调整布局
    plt.tight_layout()

    # 保存图形
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()

    logger.info(f"✅ 频率曲线图已保存: {output_path}")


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
