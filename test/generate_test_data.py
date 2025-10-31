#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生成测试用降雨数据

用于测试暴雨频率分析程序
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta


def generate_test_rainfall_data(years=30, output_file='test_rainfall_data.xlsx'):
    """
    生成测试用逐小时降雨数据

    Parameters:
    -----------
    years : int
        生成年数
    output_file : str
        输出文件名
    """

    print(f"生成 {years} 年测试降雨数据...")

    # 起始时间
    start_time = datetime(2000, 1, 1, 0, 0, 0)

    # 生成时间序列(逐小时)
    total_hours = years * 365 * 24
    timestamps = [start_time + timedelta(hours=i) for i in range(total_hours)]

    # 生成降雨数据
    np.random.seed(42)  # 固定随机种子便于复现

    # 基础降雨量(大部分时间无雨)
    rainfall = np.zeros(total_hours)

    # 模拟降雨事件
    n_events = years * 20  # 每年约20次降雨事件

    for _ in range(n_events):
        # 随机选择起始时刻
        start_idx = np.random.randint(0, total_hours - 72)

        # 降雨持续时长(6-72小时)
        duration = np.random.randint(6, 72)

        # 降雨总量(20-300mm)
        total_rainfall = np.random.uniform(20, 300)

        # 雨型(前期、中期、后期集中)
        rain_type = np.random.choice(['front', 'middle', 'end'])

        if rain_type == 'front':
            # 前期集中型
            weights = np.exp(-np.linspace(0, 3, duration))
        elif rain_type == 'middle':
            # 中期集中型
            weights = np.exp(-((np.linspace(0, duration-1, duration) - duration/2)**2) / (duration/4))
        else:
            # 后期集中型
            weights = np.exp(np.linspace(-3, 0, duration))

        # 归一化
        weights = weights / np.sum(weights) * total_rainfall

        # 叠加到基础降雨
        for i in range(duration):
            if start_idx + i < total_hours:
                rainfall[start_idx + i] += weights[i]

    # 添加一些极端暴雨事件(用于测试频率分析)
    extreme_events = [
        {'year_offset': 5, 'month': 7, 'day': 15, 'duration': 24, 'total': 250},
        {'year_offset': 12, 'month': 8, 'day': 20, 'duration': 48, 'total': 320},
        {'year_offset': 23, 'month': 6, 'day': 10, 'duration': 36, 'total': 280},
    ]

    for event in extreme_events:
        event_time = datetime(2000 + event['year_offset'], event['month'], event['day'])
        event_idx = int((event_time - start_time).total_seconds() / 3600)

        if 0 <= event_idx < total_hours - event['duration']:
            # 中期集中型
            duration = event['duration']
            weights = np.exp(-((np.linspace(0, duration-1, duration) - duration/2)**2) / (duration/6))
            weights = weights / np.sum(weights) * event['total']

            for i in range(duration):
                rainfall[event_idx + i] = max(rainfall[event_idx + i], weights[i])

    # 添加少量缺测(模拟真实情况)
    n_missing = int(total_hours * 0.02)  # 2%缺测率
    missing_indices = np.random.choice(total_hours, n_missing, replace=False)
    rainfall[missing_indices] = np.nan

    # 添加少量异常值(模拟仪器故障)
    n_outliers = 5
    outlier_indices = np.random.choice(total_hours, n_outliers, replace=False)
    rainfall[outlier_indices] = np.random.uniform(150, 200)

    # 创建DataFrame
    df = pd.DataFrame({
        '时间': timestamps,
        '降雨量(mm/h)': rainfall
    })

    # 保存到Excel
    df.to_excel(output_file, index=False)

    print(f"✅ 测试数据已保存: {output_file}")
    print(f"   时间范围: {timestamps[0]} ~ {timestamps[-1]}")
    print(f"   记录总数: {len(timestamps)}")
    print(f"   降雨总量: {np.nansum(rainfall):.1f} mm")
    print(f"   最大小时雨强: {np.nanmax(rainfall):.1f} mm/h")
    print(f"   缺测数量: {n_missing} ({n_missing/total_hours*100:.2f}%)")

    return output_file


if __name__ == '__main__':
    # 生成30年测试数据
    generate_test_rainfall_data(years=30, output_file='test_rainfall_data.xlsx')
