#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
滑动窗口数据容器
用于滑动平均排频方法
"""

import numpy as np
import pandas as pd
import logging
from datetime import timedelta

logger = logging.getLogger(__name__)


class SlidingWindowData:
    """滑动窗口数据序列容器"""

    def __init__(self, duration):
        self.duration = duration  # 历时(小时)
        self.values = np.array([])  # 滑动窗口值数组
        self.timestamps = []  # 时间戳数组
        self.start_times = []  # 窗口开始时间数组
        self.end_times = []  # 窗口结束时间数组

    def set_data(self, values, timestamps, start_times, end_times):
        """
        设置滑动窗口数据

        Parameters:
        -----------
        values : np.ndarray
            滑动窗口累计降雨量数组
        timestamps : list
            窗口中心时间戳数组
        start_times : list
            窗口开始时间数组
        end_times : list
            窗口结束时间数组
        """
        self.values = np.array(values)
        self.timestamps = timestamps
        self.start_times = start_times
        self.end_times = end_times

    def sort_descending(self):
        """降序排列"""
        sorted_indices = np.argsort(self.values)[::-1]
        self.values = self.values[sorted_indices]
        self.timestamps = [self.timestamps[i] for i in sorted_indices]
        self.start_times = [self.start_times[i] for i in sorted_indices]
        self.end_times = [self.end_times[i] for i in sorted_indices]

    def calculate_empirical_freq(self):
        """
        计算经验频率 - Weibull公式: P = m/(n+1)

        Returns:
        --------
        np.ndarray
            经验频率数组
        """
        n = len(self.values)
        if n == 0:
            return np.array([])

        # 确保降序排列
        self.sort_descending()

        # Weibull公式: P = m/(n+1)
        m = np.arange(1, n + 1)
        empirical_freq = m / (n + 1)

        return empirical_freq

    
    def get_statistics(self):
        """
        获取统计信息

        Returns:
        --------
        dict
            统计信息
        """
        if len(self.values) == 0:
            return {
                'count': 0,
                'mean': 0,
                'std': 0,
                'min': 0,
                'max': 0,
                'cv': 0
            }

        mean_val = np.mean(self.values)
        std_val = np.std(self.values, ddof=1) if len(self.values) > 1 else 0.0
        cv_val = std_val / mean_val if mean_val > 0 else 0.0

        return {
            'count': len(self.values),
            'mean': float(mean_val),
            'std': float(std_val),
            'min': float(np.min(self.values)),
            'max': float(np.max(self.values)),
            'cv': float(cv_val)
        }

    def extract_annual_maximum(self, water_year_start=(1, 1)):
        """
        从滑动窗口数据中提取年最大值

        Parameters:
        -----------
        water_year_start : tuple
            水文年度起始(month, day)

        Returns:
        --------
        list of dict
            年最大值列表，每个元素包含年份、时间、值等信息
        """
        if len(self.values) == 0:
            return []

        # 按水文年度分组
        annual_max_data = []
        current_year = None
        current_max = None
        current_max_info = None

        for i, (timestamp, value, start_time, end_time) in enumerate(
            zip(self.timestamps, self.values, self.start_times, self.end_times)
        ):
            # 确定所属水文年度
            year = timestamp.year
            if (timestamp.month < water_year_start[0]) or \
               (timestamp.month == water_year_start[0] and timestamp.day < water_year_start[1]):
                year -= 1

            # 新的水文年度
            if current_year != year:
                if current_max_info is not None:
                    annual_max_data.append(current_max_info)
                current_year = year
                current_max = value
                current_max_info = {
                    'year': year,
                    'start_time': start_time,
                    'end_time': end_time,
                    'center_time': timestamp,
                    'max_value': value,
                    'duration_hours': self.duration
                }
            else:
                # 更新当前年度最大值
                if value > current_max:
                    current_max = value
                    current_max_info = {
                        'year': year,
                        'start_time': start_time,
                        'end_time': end_time,
                        'center_time': timestamp,
                        'max_value': value,
                        'duration_hours': self.duration
                    }

        # 添加最后一个年度的最大值
        if current_max_info is not None:
            annual_max_data.append(current_max_info)

        return annual_max_data


class SlidingWindowExtractor:
    """滑动窗口数据提取器"""

    def __init__(self):
        """初始化滑动窗口提取器"""

    def extract_sliding_windows(self, rainfall_data, duration_hours):
        """
        提取指定历时的滑动窗口数据

        Parameters:
        -----------
        rainfall_data : RainfallSeries
            降雨数据对象
        duration_hours : int
            分析历时(小时数)

        Returns:
        --------
        SlidingWindowData
            滑动窗口数据对象
        """
        logger.info(f"提取{duration_hours}h滑动窗口数据...")

        # 获取时间序列和降雨量数据
        timestamps = rainfall_data.timestamps
        rainfall_values = rainfall_data.values

        # 根据历时选择对应的累计降雨量计算方法
        if duration_hours == 24:
            cumulative_values = self._calculate_24h_cumulative(rainfall_values, timestamps)
        elif duration_hours == 72:
            cumulative_values = self._calculate_72h_cumulative(rainfall_values, timestamps)
        elif duration_hours == 168:
            cumulative_values = self._calculate_168h_cumulative(rainfall_values, timestamps)
        else:
            logger.warning(f"不支持的历时: {duration_hours}小时")
            return SlidingWindowData(duration_hours)

        # 过滤无效值
        valid_indices = ~np.isnan(cumulative_values)
        valid_values = cumulative_values[valid_indices]
        valid_timestamps = [timestamps[i] for i in range(len(valid_indices)) if valid_indices[i]]

        if len(valid_values) == 0:
            logger.warning(f"⚠️ {duration_hours}h 历时无有效滑动窗口数据!")
            return SlidingWindowData(duration_hours)

        # 计算窗口开始和结束时间
        start_times = []
        end_times = []
        for i, timestamp in enumerate(valid_timestamps):
            start_time = timestamp - timedelta(hours=duration_hours/2)
            end_time = timestamp + timedelta(hours=duration_hours/2)
            start_times.append(start_time)
            end_times.append(end_time)

        # 创建滑动窗口数据对象
        sliding_data = SlidingWindowData(duration_hours)
        sliding_data.set_data(valid_values, valid_timestamps, start_times, end_times)

        # 计算统计信息
        stats = sliding_data.get_statistics()
        logger.info(
            f"{duration_hours}h 滑动窗口: "
            f"数据点数={stats['count']}, "
            f"最大值={stats['max']:.1f}mm, "
            f"均值={stats['mean']:.1f}mm"
        )

        return sliding_data

    def _calculate_24h_cumulative(self, rainfall_values, timestamps):
        """计算24小时滑动累计降雨量"""
        return self._calculate_sliding_cumulative(rainfall_values, 24)

    def _calculate_72h_cumulative(self, rainfall_values, timestamps):
        """计算72小时滑动累计降雨量"""
        return self._calculate_sliding_cumulative(rainfall_values, 72)

    def _calculate_168h_cumulative(self, rainfall_values, timestamps):
        """计算168小时滑动累计降雨量"""
        return self._calculate_sliding_cumulative(rainfall_values, 168)

    def _calculate_sliding_cumulative(self, rainfall_values, window_size):
        """
        计算滑动窗口累计降雨量

        Parameters:
        -----------
        rainfall_values : np.ndarray
            降雨量数组
        window_size : int
            窗口大小(小时数)

        Returns:
        --------
        np.ndarray
            滑动累计降雨量数组
        """
        n = len(rainfall_values)
        if n < window_size:
            logger.warning(f"数据长度({n})小于窗口大小({window_size})")
            return np.array([])

        # 使用卷积计算滑动累计
        cumulative_values = np.convolve(rainfall_values,
                                       np.ones(window_size),
                                       mode='valid')

        return cumulative_values