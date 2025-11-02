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
from .sliding_window_data import SlidingWindowExtractor, SlidingWindowData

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
        self.sliding_windows = {}  # {duration: SlidingWindowData} - 年最大值数据
        self.all_sliding_windows = {}  # {duration: SlidingWindowData} - 完整滑动窗口数据
        self.distributions = {}  # {duration: Pearson3Distribution}
        self.water_years = []

    def extract_event_max(self, water_year_start=(1, 1)):
        """
        提取场次最大值排频数据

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

    def extract_annual_max_from_sliding_windows(self, water_year_start=(1, 1)):
        """
        提取年最大值排频数据（年最大值排频方法）

        Parameters:
        -----------
        water_year_start : tuple
            水文年度起始(month, day)
        """
        logger.info("="*80)
        logger.info("开始提取年最大值数据")
        logger.info("="*80)

        # 初始化滑动窗口提取器
        extractor = SlidingWindowExtractor()

        # 对每个历时提取滑动窗口数据
        for duration in self.durations:
            # 首先提取所有滑动窗口数据
            sliding_data = extractor.extract_sliding_windows(self.rainfall_data, duration)

            if len(sliding_data.values) == 0:
                logger.warning(f"⚠️ {duration}h 历时无有效滑动窗口数据!")
                continue

            # 保存完整的滑动窗口数据
            self.all_sliding_windows[duration] = sliding_data

            # 然后从滑动窗口数据中提取年最大值
            annual_max_data = sliding_data.extract_annual_maximum(water_year_start)

            if len(annual_max_data) == 0:
                logger.warning(f"⚠️ {duration}h 历时无有效年最大值数据!")
                continue

            # 创建新的SlidingWindowData对象，只包含年最大值
            annual_max_sliding_data = SlidingWindowData(duration)
            annual_max_values = [item['max_value'] for item in annual_max_data]
            annual_max_timestamps = [item['center_time'] for item in annual_max_data]
            annual_max_start_times = [item['start_time'] for item in annual_max_data]
            annual_max_end_times = [item['end_time'] for item in annual_max_data]

            annual_max_sliding_data.set_data(
                annual_max_values,
                annual_max_timestamps,
                annual_max_start_times,
                annual_max_end_times
            )

            self.sliding_windows[duration] = annual_max_sliding_data

            # 计算统计信息
            stats = annual_max_sliding_data.get_statistics()
            logger.info(
                f"{duration}h 年最大值: "
                f"年数={stats['count']}, "
                f"最大值={stats['max']:.1f}mm, "
                f"均值={stats['mean']:.1f}mm"
            )

    def fit_distributions(self, cs_cv_ratio=3.5, method='moments', distribution_params=None, frequency_method='event_based'):
        """
        拟合P-III分布

        Parameters:
        -----------
        cs_cv_ratio : float
            Cs/Cv比值
        method : str
            参数估计方法
        distribution_params : dict, optional
            手动设置的分布参数
        frequency_method : str
            排频方法: 'event_based'(场次排频), 'sliding_window'(滑动平均排频)
        """
        logger.info("="*80)
        logger.info("开始拟合P-III分布")
        logger.info(f"排频方法: {frequency_method}")
        logger.info("="*80)

        if frequency_method == 'event_based':
            # 场次排频方法
            logger.info("使用场次排频方法")
            for duration, rainfall_event in self.rainfall_events.items():
                logger.info(f"\n拟合 {duration}h 历时分布...")

                # 获取该历时对应的分布参数
                params_for_duration = None
                if distribution_params:
                    # 优先使用按历时设置的参数
                    if 'duration_specific' in distribution_params and str(duration) in distribution_params['duration_specific']:
                        params_for_duration = distribution_params['duration_specific'][str(duration)]
                        logger.info(f"使用 {duration}h 专用参数: {params_for_duration}")
                    # 其次使用统一参数
                    elif any(key in distribution_params for key in ['X', 'Cv', 'Cs']):
                        params_for_duration = {k: v for k, v in distribution_params.items() if k in ['X', 'Cv', 'Cs']}
                        logger.info(f"使用统一参数: {params_for_duration}")

                # 创建分布对象并拟合
                dist = Pearson3Distribution()
                if params_for_duration:
                    dist.fit(
                        rainfall_event.values,
                        cs_cv_ratio=cs_cv_ratio,
                        method=method,
                        X=params_for_duration.get('X'),
                        Cv=params_for_duration.get('Cv'),
                        Cs=params_for_duration.get('Cs')
                    )
                else:
                    dist.fit(rainfall_event.values, cs_cv_ratio=cs_cv_ratio, method=method)

                # 计算理论值用于检验
                empirical_freq = rainfall_event.calculate_empirical_freq()
                observed_values = rainfall_event.values

                theoretical_values = []

                for P in empirical_freq:
                    X_p = dist.quantile(P)
                    theoretical_values.append(X_p)

                theoretical_values = np.array(theoretical_values)

                # 拟合检验
                gof = dist.compute_goodness_of_fit(observed_values, theoretical_values)

                logger.info(
                    f"统计参数: 均值={dist.mean:.1f}mm, "
                    f"Cv={dist.cv:.3f}, Cs={dist.cs:.3f}"
                )
                logger.info(
                    f"拟合检验: R={gof['R']:.3f}, "
                    f"RMSE={gof['RMSE']:.2f}mm ({gof['RMSE_percent']:.1f}%)"
                )

                # 保存分布(在循环内保存每个历时的分布)
                self.distributions[duration] = dist

        elif frequency_method == 'annual_max':
            # 年最大值排频方法
            logger.info("使用年最大值排频方法")
            for duration, sliding_data in self.sliding_windows.items():
                logger.info(f"\n拟合 {duration}h 历时分布...")

                # 获取该历时对应的分布参数
                params_for_duration = None
                if distribution_params:
                    # 优先使用按历时设置的参数
                    if 'duration_specific' in distribution_params and str(duration) in distribution_params['duration_specific']:
                        params_for_duration = distribution_params['duration_specific'][str(duration)]
                        logger.info(f"使用 {duration}h 专用参数: {params_for_duration}")
                    # 其次使用统一参数
                    elif any(key in distribution_params for key in ['X', 'Cv', 'Cs']):
                        params_for_duration = {k: v for k, v in distribution_params.items() if k in ['X', 'Cv', 'Cs']}
                        logger.info(f"使用统一参数: {params_for_duration}")

                # 创建分布对象并拟合
                dist = Pearson3Distribution()
                if params_for_duration:
                    dist.fit(
                        sliding_data.values,
                        cs_cv_ratio=cs_cv_ratio,
                        method=method,
                        X=params_for_duration.get('X'),
                        Cv=params_for_duration.get('Cv'),
                        Cs=params_for_duration.get('Cs')
                    )
                else:
                    dist.fit(sliding_data.values, cs_cv_ratio=cs_cv_ratio, method=method)

                # 计算理论值用于检验
                empirical_freq = sliding_data.calculate_empirical_freq()
                observed_values = sliding_data.values

                theoretical_values = []

                for P in empirical_freq:
                    X_p = dist.quantile(P)
                    theoretical_values.append(X_p)

                theoretical_values = np.array(theoretical_values)

                # 拟合检验
                gof = dist.compute_goodness_of_fit(observed_values, theoretical_values)

                logger.info(
                    f"统计参数: 均值={dist.mean:.1f}mm, "
                    f"Cv={dist.cv:.3f}, Cs={dist.cs:.3f}"
                )
                logger.info(
                    f"拟合检验: R={gof['R']:.3f}, "
                    f"RMSE={gof['RMSE']:.2f}mm ({gof['RMSE_percent']:.1f}%)"
                )

                # 保存分布(在循环内保存每个历时的分布)
                self.distributions[duration] = dist

        else:
            logger.error(f"不支持的排频方法: {frequency_method}")
            return

    def calculate_design_values(self, P_list, frequency_method='event_based'):
        """
        计算设计暴雨值

        Parameters:
        -----------
        P_list : list of float
            设计频率列表,如 [0.01, 0.02, 0.05, 0.10]
        frequency_method : str
            排频方法: 'event_based'(场次排频), 'sliding_window'(滑动平均排频)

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

            for P in P_list:
                # 计算设计值
                X_p = dist.quantile(P)

                # 重现期
                T = 1.0 / P

                result = {
                    'duration': duration,
                    'frequency_P': P,
                    'return_period_T': T,
                    'design_value': X_p,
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

    def get_sliding_sum_data(self):
        """
        获取滑动求和数据，用于输出表格

        Returns:
        --------
        pd.DataFrame or None
            包含时间、降雨和各历时滑动求和的DataFrame，如果没有滑动窗口数据则返回None
        """
        # 检查是否有完整的滑动窗口数据
        if not hasattr(self, 'all_sliding_windows') or not self.all_sliding_windows:
            logger.warning("没有滑动窗口数据可用于输出")
            return None

        # 获取原始降雨数据
        rainfall_data = self.rainfall_data
        original_timestamps = rainfall_data.timestamps
        original_values = rainfall_data.values

        # 确定最大滑动窗口长度，用于对齐数据
        max_duration = max(self.durations)

        # 计算有效数据范围（考虑最长滑动窗口）
        if max_duration <= len(original_timestamps):
            # 从原始数据中截取与最长滑动窗口对应的时间范围
            start_idx = 0
            end_idx = len(original_timestamps) - max_duration + 1
            valid_timestamps = original_timestamps[start_idx:end_idx]
            valid_values = original_values[start_idx:end_idx]
        else:
            logger.warning("数据长度不足以计算滑动窗口")
            return None

        # 创建DataFrame
        df_data = {
            '时间': valid_timestamps,
            '降雨(mm/h)': valid_values
        }

        # 为每个历时添加滑动累计降雨量列
        for duration in sorted(self.durations):
            if duration in self.all_sliding_windows:
                sliding_data = self.all_sliding_windows[duration]

                # 获取对应长度的滑动窗口值
                if len(sliding_data.values) >= len(valid_timestamps):
                    sliding_values = sliding_data.values[:len(valid_timestamps)]
                else:
                    # 如果滑动窗口数据较短，用NaN填充
                    padding = np.full(len(valid_timestamps) - len(sliding_data.values), np.nan)
                    sliding_values = np.concatenate([sliding_data.values, padding])

                df_data[f'{duration}h累积降雨量(mm)'] = sliding_values
            else:
                # 如果没有该历时的数据，用NaN填充
                df_data[f'{duration}h累积降雨量(mm)'] = np.full(len(valid_timestamps), np.nan)

        return pd.DataFrame(df_data)

    def get_sorted_sliding_data_by_duration(self):
        """
        获取按历时分组的排序滑动累积雨量数据

        Returns:
        --------
        dict
            键为历时，值为包含排序后的滑动累积雨量数据的DataFrame
            每个DataFrame包含两列：时间、累积雨量(mm)
            只包含累积雨量 > 1mm 的数据，按累积雨量从大到小排序
        """
        # 检查是否有完整的滑动窗口数据
        if not hasattr(self, 'all_sliding_windows') or not self.all_sliding_windows:
            logger.warning("没有滑动窗口数据可用于排序输出")
            return {}

        sorted_data_by_duration = {}

        for duration in sorted(self.durations):
            if duration not in self.all_sliding_windows:
                logger.warning(f"没有{duration}h历时的滑动窗口数据")
                continue

            sliding_data = self.all_sliding_windows[duration]

            # 获取原始降雨数据的时间戳
            rainfall_data = self.rainfall_data
            original_timestamps = rainfall_data.timestamps

            # 创建DataFrame：时间和对应的累积雨量
            df_data = {
                '时间': sliding_data.timestamps,
                '累积雨量(mm)': sliding_data.values
            }

            df = pd.DataFrame(df_data)

            # 过滤：只保留累积雨量 > 1mm 的数据
            df_filtered = df[df['累积雨量(mm)'] > 1.0].copy()

            # 按累积雨量从大到小排序
            df_sorted = df_filtered.sort_values('累积雨量(mm)', ascending=False).reset_index(drop=True)

            if len(df_sorted) > 0:
                sorted_data_by_duration[duration] = df_sorted
                logger.info(f"✅ {duration}h历时排序数据生成完成，共{len(df_sorted)}条记录（>1mm）")
            else:
                logger.warning(f"⚠️ {duration}h历时没有超过1mm的累积雨量数据")

        return sorted_data_by_duration
