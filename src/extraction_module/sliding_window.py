#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
滑动窗口算法实现
"""

import numpy as np
import logging

logger = logging.getLogger(__name__)


def sliding_window_max(timestamps, values, window_size):
    """
    滑动窗口提取最大值

    Parameters:
    -----------
    timestamps : list
        时间戳列表
    values : np.ndarray
        降雨量数组
    window_size : int
        窗口大小(小时数)

    Returns:
    --------
    dict
        {
            'max_value': 最大累计雨量,
            'max_index': 最大值起始索引,
            'start_time': 起始时间,
            'end_time': 结束时间
        }
    """

    if len(values) < window_size:
        logger.warning(f"数据长度({len(values)})小于窗口大小({window_size})")
        return {
            'max_value': np.nan,
            'max_index': -1,
            'start_time': None,
            'end_time': None
        }

    # 初始化
    max_rainfall = 0.0
    max_start_index = 0

    # 计算初始窗口和
    current_sum = 0.0
    has_missing = False

    for i in range(window_size):
        if np.isnan(values[i]):
            has_missing = True
            break
        current_sum += values[i]

    if not has_missing:
        max_rainfall = current_sum
        max_start_index = 0

    # 滑动窗口(增量计算)
    for i in range(1, len(values) - window_size + 1):
        # 检查窗口内是否有缺测
        window_has_missing = False
        for j in range(i, i + window_size):
            if np.isnan(values[j]):
                window_has_missing = True
                break

        if window_has_missing:
            continue

        # 增量更新: 减去左端,加上右端
        current_sum = current_sum - values[i-1] + values[i+window_size-1]

        # 更新最大值
        if current_sum > max_rainfall:
            max_rainfall = current_sum
            max_start_index = i

    # 返回结果
    if max_start_index + window_size <= len(timestamps):
        return {
            'max_value': float(max_rainfall),
            'max_index': max_start_index,
            'start_time': timestamps[max_start_index],
            'end_time': timestamps[max_start_index + window_size - 1]
        }
    else:
        return {
            'max_value': float(max_rainfall),
            'max_index': max_start_index,
            'start_time': timestamps[max_start_index] if max_start_index < len(timestamps) else None,
            'end_time': timestamps[-1] if timestamps else None
        }


def extract_annual_maximum_for_duration(water_years, duration):
    """
    对指定历时提取所有年份的最大值

    Parameters:
    -----------
    water_years : list of dict
        水文年度数据列表
    duration : int
        历时(小时数)

    Returns:
    --------
    list of dict
        年最大值序列
    """

    logger.info(f"提取 {duration}h 历时年最大值...")

    annual_maxima = []

    for year_data in water_years:
        if not year_data.get('valid', True):
            continue

        # 提取该年度数据
        timestamps = year_data['timestamps']
        values = year_data['values']

        # 滑动窗口提取最大值
        result = sliding_window_max(timestamps, values, duration)

        if not np.isnan(result['max_value']):
            annual_maxima.append({
                'year': year_data['year'],
                'duration': duration,
                'max_value': result['max_value'],
                'start_time': result['start_time'],
                'end_time': result['end_time'],
                'start_index': result['max_index']
            })
        else:
            logger.warning(
                f"⚠️ {year_data['year']}年 {duration}h 历时无法提取有效最大值"
            )

    logger.info(f"{duration}h 历时提取完成: {len(annual_maxima)} 个有效年份")

    return annual_maxima
