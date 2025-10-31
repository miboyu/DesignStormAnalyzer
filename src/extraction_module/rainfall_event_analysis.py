#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
场次暴雨排频分析器
修改为场次暴雨排频方法，替代原来的年最大值法
"""

import numpy as np
import pandas as pd
import logging
from datetime import timedelta
from ..frequency_module.pearson3 import Pearson3Distribution

logger = logging.getLogger(__name__)


class RainfallEvent:
    """暴雨场次序列容器"""

    def __init__(self, duration):
        self.duration = duration  # 历时(小时)
        self.events = []  # 场次列表
        self.values = np.array([])  # 场次累计降雨量数组

    def set_data(self, events_list):
        """
        设置场次数据

        Parameters:
        -----------
        events_list : list of dict
            暴雨场次列表
        """
        self.events = events_list
        self.values = np.array([event['cumulative_rainfall'] for event in events_list])

    def sort_descending(self):
        """降序排列"""
        sorted_indices = np.argsort(self.values)[::-1]
        self.values = self.values[sorted_indices]
        self.events = [self.events[i] for i in sorted_indices]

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

    def find_closest_to(self, target_value):
        """
        查找最接近目标值的历史场次

        Parameters:
        -----------
        target_value : float
            目标雨量值

        Returns:
        --------
        dict
            最接近的场次信息
        """
        if len(self.values) == 0:
            return None

        # 计算差值
        diffs = np.abs(self.values - target_value)
        min_idx = np.argmin(diffs)

        diff_percent = (self.values[min_idx] - target_value) / target_value * 100

        event = self.events[min_idx]
        return {
            'event_index': min_idx,  # 添加场次索引
            'start_time': event['start_time'],
            'end_time': event['end_time'],
            'max_time': event['max_time'],
            'value': float(self.values[min_idx]),
            'cumulative_rainfall': float(self.values[min_idx]),  # 累计降雨量
            'duration_hours': event['duration_hours'],
            'max_rainfall': event['max_rainfall'],
            'avg_intensity': event['avg_intensity'],
            'diff': float(diffs[min_idx]),
            'diff_percent': float(diff_percent)
        }


class RainfallEventExtractor:
    """暴雨场次提取器"""

    def __init__(self, min_rainfall_threshold=0.1, min_dry_hours=6, min_event_duration=3):
        """
        初始化场次提取器

        参数:
        min_rainfall_threshold: float - 降雨阈值(mm/h)，小于此值认为无雨
        min_dry_hours: int - 最小无雨间隔(小时)，用于分割场次
        min_event_duration: int - 最小场次持续时间(小时)
        """
        self.min_rainfall_threshold = min_rainfall_threshold
        self.min_dry_hours = min_dry_hours
        self.min_event_duration = min_event_duration

    def extract_events(self, rainfall_data, duration_hours):
        """
        提取指定历时的暴雨场次

        参数:
        rainfall_data: RainfallSeries - 降雨数据对象
        duration_hours: int - 分析历时(小时数)

        返回:
        list: 场次列表
        """
        logger.info(f"提取{duration_hours}h历时暴雨场次...")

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
            return []

        # 场次识别
        events = []
        current_event = None

        for i, (time, rainfall) in enumerate(zip(timestamps, cumulative_values)):
            # 检查是否达到降雨阈值
            if rainfall >= self.min_rainfall_threshold:
                if current_event is None:
                    # 开始新场次
                    current_event = {
                        'start_time': time,
                        'start_index': i,
                        'max_rainfall': rainfall,
                        'max_time': time,
                        'total_hours': 1,
                        'cumulative_rainfall': rainfall,
                        'duration_hours': duration_hours
                    }
                else:
                    # 更新当前场次
                    current_event['cumulative_rainfall'] = max(current_event['cumulative_rainfall'], rainfall)
                    if rainfall > current_event['max_rainfall']:
                        current_event['max_rainfall'] = rainfall
                        current_event['max_time'] = time
                    current_event['total_hours'] += 1

            else:
                # 降雨量小于阈值，检查是否结束场次
                if current_event is not None:
                    # 计算无雨小时数
                    dry_hours = self._count_consecutive_dry_hours(cumulative_values, i)

                    if dry_hours >= self.min_dry_hours:
                        # 场次结束
                        current_event['end_time'] = time
                        current_event['end_index'] = i

                        # 计算平均降雨强度
                        current_event['avg_intensity'] = current_event['cumulative_rainfall'] / current_event['duration_hours']

                        # 检查最小持续时间
                        if current_event['total_hours'] >= self.min_event_duration:
                            events.append(current_event)

                        current_event = None

        # 处理最后一个未结束的场次
        if current_event is not None:
            current_event['end_time'] = timestamps[-1]
            current_event['end_index'] = len(timestamps) - 1
            current_event['avg_intensity'] = current_event['cumulative_rainfall'] / current_event['duration_hours']

            if current_event['total_hours'] >= self.min_event_duration:
                events.append(current_event)

        logger.info(f"识别到 {len(events)} 个{duration_hours}h暴雨场次")
        return events

    def _calculate_24h_cumulative(self, rainfall_values, timestamps):
        """计算24h累计降雨量（简化实现）"""
        # 使用前向滑动求和
        window_size = 24
        cumulative = []

        for i in range(len(rainfall_values)):
            end_idx = min(i + window_size, len(rainfall_values))
            cum_value = np.sum(rainfall_values[i:end_idx])
            cumulative.append(cum_value)

        return cumulative

    def _calculate_72h_cumulative(self, rainfall_values, timestamps):
        """计算72h累计降雨量（简化实现）"""
        window_size = 72
        cumulative = []

        for i in range(len(rainfall_values)):
            end_idx = min(i + window_size, len(rainfall_values))
            cum_value = np.sum(rainfall_values[i:end_idx])
            cumulative.append(cum_value)

        return cumulative

    def _calculate_168h_cumulative(self, rainfall_values, timestamps):
        """计算168h累计降雨量（简化实现）"""
        window_size = 168
        cumulative = []

        for i in range(len(rainfall_values)):
            end_idx = min(i + window_size, len(rainfall_values))
            cum_value = np.sum(rainfall_values[i:end_idx])
            cumulative.append(cum_value)

        return cumulative

    def _count_consecutive_dry_hours(self, cumulative_values, current_index):
        """计算连续无雨小时数"""
        dry_count = 0

        # 向前检查无雨小时数
        for i in range(current_index, min(current_index + self.min_dry_hours, len(cumulative_values))):
            if i < len(cumulative_values) and cumulative_values[i] < self.min_rainfall_threshold:
                dry_count += 1
            else:
                break

        return dry_count


class FrequencyAnalyzer:
    """频率分析主控类"""

    def __init__(self, rainfall_data, durations):
        """
        Parameters:
        -----------
        rainfall_data : RainfallSeries
            降雨数据对象
        durations : list of int
            分析历时列表,如 [24, 72, 168]
        """
        self.rainfall_data = rainfall_data
        self.durations = durations
        self.rainfall_events = {}  # {duration: RainfallEvent}
        self.distributions = {}  # {duration: Pearson3Distribution}
        self.water_years = []

    def extract_annual_maximum(self, water_year_start=(1, 1)):
        """
        提取暴雨场次（保持接口兼容性，实际执行场次排频）

        Parameters:
        -----------
        water_year_start : tuple
            水文年度起始(month, day)
        """
        logger.info("="*80)
        logger.info("开始提取暴雨场次")
        logger.info("="*80)

        # 初始化场次提取器
        extractor = RainfallEventExtractor(
            min_rainfall_threshold=0.1,
            min_dry_hours=6,
            min_event_duration=3
        )

        # 对每个历时提取暴雨场次
        for duration in self.durations:
            events_list = extractor.extract_events(self.rainfall_data, duration)

            if len(events_list) == 0:
                logger.warning(f"⚠️ {duration}h 历时无有效暴雨场次!")
                continue

            # 创建RainfallEvent对象
            rainfall_event = RainfallEvent(duration)
            rainfall_event.set_data(events_list)

            self.rainfall_events[duration] = rainfall_event

            # 计算统计信息
            rainfall_values = [event['cumulative_rainfall'] for event in events_list]
            logger.info(
                f"{duration}h 历时: "
                f"场次数={len(events_list)}, "
                f"最大值={np.max(rainfall_values):.1f}mm, "
                f"均值={np.mean(rainfall_values):.1f}mm"
            )

    def fit_distributions(self, cs_cv_ratio=3.5, method='moments'):
        """
        拟合P-III分布

        Parameters:
        -----------
        cs_cv_ratio : float
            Cs/Cv比值
        method : str
            参数估计方法
        """
        logger.info("="*80)
        logger.info("开始拟合P-III分布")
        logger.info("="*80)

        for duration, rainfall_event in self.rainfall_events.items():
            logger.info(f"\n拟合 {duration}h 历时分布...")

            # 创建分布对象并拟合
            dist = Pearson3Distribution()
            dist.fit(rainfall_event.values, cs_cv_ratio=cs_cv_ratio, method=method)

            # 计算理论值用于检验
            empirical_freq = rainfall_event.calculate_empirical_freq()
            theoretical_values = []

            for P in empirical_freq:
                X_p = dist.quantile(P)
                theoretical_values.append(X_p)

            theoretical_values = np.array(theoretical_values)

            # 拟合检验
            gof = dist.compute_goodness_of_fit(rainfall_event.values, theoretical_values)

            logger.info(
                f"统计参数: 均值={dist.mean:.1f}mm, "
                f"Cv={dist.cv:.3f}, Cs={dist.cs:.3f}"
            )
            logger.info(
                f"拟合检验: R={gof['R']:.3f}, "
                f"RMSE={gof['RMSE']:.2f}mm ({gof['RMSE_percent']:.1f}%)"
            )

            # 保存分布
            self.distributions[duration] = dist

    def calculate_design_values(self, P_list):
        """
        计算设计暴雨值

        Parameters:
        -----------
        P_list : list of float
            设计频率列表,如 [0.01, 0.02, 0.05, 0.10]

        Returns:
        --------
        list of dict
            设计暴雨结果列表
        """
        logger.info("="*80)
        logger.info("计算设计暴雨值")
        logger.info("="*80)

        design_results = []

        for duration in self.durations:
            if duration not in self.distributions:
                logger.warning(f"⚠️ {duration}h 历时无分布模型,跳过")
                continue

            dist = self.distributions[duration]
            rainfall_event = self.rainfall_events[duration]

            for P in P_list:
                # 计算设计值
                X_p = dist.quantile(P)

                # 反查历史极值
                closest_event = rainfall_event.find_closest_to(X_p)

                # 重现期
                T = 1.0 / P

                result = {
                    'duration': duration,
                    'frequency_P': P,
                    'return_period_T': T,
                    'design_value': X_p,
                    'closest_event': closest_event,
                    'distribution': {
                        'mean': dist.mean,
                        'cv': dist.cv,
                        'cs': dist.cs,
                        'goodness_of_fit': dist.goodness_of_fit
                    }
                }

                design_results.append(result)

                logger.info(
                    f"{duration}h, P={P*100:.1f}% ({T:.0f}年一遇): "
                    f"设计值={X_p:.1f}mm"
                )

        return design_results
