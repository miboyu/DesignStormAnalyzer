#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
降雨序列数据容器和加载器
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
import logging


logger = logging.getLogger(__name__)


class RainfallSeries:
    """降雨序列数据容器"""

    def __init__(self) -> None:
        self.timestamps: List[datetime] = []  # 时间戳列表
        self.values: np.ndarray = np.array([])  # 降雨量数组(mm)
        self.quality_flags: np.ndarray = np.array([])  # 质量标记(0正常/1缺测/2异常)
        self.metadata: Dict[str, Any] = {}  # 元数据

        # 质量控制结果
        self.missing_segments: List[Dict[str, Any]] = []
        self.outliers: List[Dict[str, Any]] = []
        self.quality_report: Dict[str, float] = {}

    def load_from_file(self, filepath: Union[str, Path], sheet_name: Optional[str] = None,
                      time_column: int = 0, value_column: int = 1) -> 'RainfallSeries':
        """
        从Excel文件加载数据

        Parameters:
        -----------
        filepath : str
            Excel文件路径
        sheet_name : str, optional
            Sheet名称,默认使用第一个sheet
        time_column : int
            时间列索引(0-based)
        value_column : int
            降雨量列索引(0-based)
        """
        logger.info(f"加载数据文件: {filepath}")

        # 读取Excel
        try:
            df = pd.read_excel(filepath, sheet_name=sheet_name or 0)
        except Exception as e:
            raise ValueError(f"无法读取Excel文件: {str(e)}")

        # 提取时间和降雨量列
        if df.shape[1] < 2:
            raise ValueError("Excel文件至少需要2列数据(时间和降雨量)")

        time_col = df.iloc[:, time_column]
        value_col = df.iloc[:, value_column]

        # 解析时间戳
        self.timestamps = pd.to_datetime(time_col).tolist()

        # 解析降雨量
        self.values = pd.to_numeric(value_col, errors='coerce').values

        # 初始化质量标记(0=正常)
        self.quality_flags = np.zeros(len(self.values), dtype=int)

        # 标记NaN为缺测
        nan_mask = np.isnan(self.values)
        self.quality_flags[nan_mask] = 1

        # 保存元数据
        self.metadata = {
            'source_file': str(filepath),
            'sheet_name': sheet_name or '第一个sheet',
            'start_time': self.timestamps[0] if self.timestamps else None,
            'end_time': self.timestamps[-1] if self.timestamps else None,
            'total_records': len(self.timestamps),
            'missing_count': np.sum(nan_mask),
        }

        logger.info(f"数据加载完成:")
        logger.info(f"  时间范围: {self.metadata['start_time']} ~ {self.metadata['end_time']}")
        logger.info(f"  记录总数: {self.metadata['total_records']}")
        logger.info(f"  缺测数量: {self.metadata['missing_count']}")

        # 排序和去重
        self._sort_and_deduplicate()

        return self

    def _sort_and_deduplicate(self):
        """时间序列排序与去重"""
        logger.info("执行时间序列排序和去重...")

        # 创建DataFrame便于操作
        df = pd.DataFrame({
            'time': self.timestamps,
            'value': self.values,
            'flag': self.quality_flags
        })

        # 按时间排序
        df = df.sort_values('time').reset_index(drop=True)

        # 检测重复时间戳
        duplicates = df.duplicated(subset=['time'], keep=False)
        if duplicates.any():
            dup_count = duplicates.sum()
            logger.warning(f"⚠️ 发现 {dup_count} 个重复时间戳")

            # 对重复时间戳,保留第一个或取平均
            df = df.groupby('time', as_index=False).agg({
                'value': 'mean',
                'flag': 'max'  # 保留最严重的标记
            })

            logger.info(f"去重后保留 {len(df)} 条记录")

        # 更新数据
        self.timestamps = df['time'].tolist()
        self.values = df['value'].values
        self.quality_flags = df['flag'].values

    def check_continuity(self):
        """时间序列连续性检查"""
        logger.info("执行时间序列连续性检查...")

        if len(self.timestamps) < 2:
            logger.warning("数据不足,无法检查连续性")
            return

        # 计算时间间隔
        intervals = []
        for i in range(len(self.timestamps) - 1):
            delta = (self.timestamps[i+1] - self.timestamps[i]).total_seconds() / 3600
            intervals.append(delta)

        intervals = np.array(intervals)

        # 期望间隔为1小时
        expected_interval = 1.0

        # 检测缺测时段
        self.missing_segments = []
        total_missing_hours = 0

        for i, interval in enumerate(intervals):
            if abs(interval - expected_interval) > 0.01:  # 容差0.01小时
                gap_hours = interval - expected_interval
                if gap_hours > 0:
                    self.missing_segments.append({
                        'start': self.timestamps[i],
                        'end': self.timestamps[i+1],
                        'gap_hours': gap_hours
                    })
                    total_missing_hours += gap_hours

        # 统计缺测率
        if self.timestamps:
            total_hours = (self.timestamps[-1] - self.timestamps[0]).total_seconds() / 3600
            missing_rate = total_missing_hours / total_hours if total_hours > 0 else 0
        else:
            missing_rate = 0

        self.quality_report['missing_segments'] = len(self.missing_segments)
        self.quality_report['total_missing_hours'] = total_missing_hours
        self.quality_report['missing_rate'] = missing_rate

        logger.info(f"连续性检查完成:")
        logger.info(f"  缺测时段数: {len(self.missing_segments)}")
        logger.info(f"  缺测总时长: {total_missing_hours:.1f} 小时")
        logger.info(f"  缺测率: {missing_rate*100:.2f}%")

        # 质量判断
        if missing_rate < 0.03:
            logger.info("✅ 数据质量: 合格,可直接用于分析")
        elif missing_rate < 0.10:
            logger.warning("⚠️ 数据质量: 需插补后使用")
        else:
            logger.error("❌ 数据质量: 不足,需补充监测或谨慎使用")

    def detect_outliers(self, method='3sigma', extreme_threshold=200.0):
        """
        异常值识别

        Parameters:
        -----------
        method : str
            检测方法: '3sigma', 'iqr', 'isolation', 'all'
        extreme_threshold : float
            极端降雨阈值(mm/h)，用于物理异常值检测
        """
        logger.info(f"执行异常值检测(方法: {method})...")

        self.outliers = []

        # 获取有效数据(排除缺测)
        valid_mask = ~np.isnan(self.values)
        valid_values = self.values[valid_mask]

        if len(valid_values) == 0:
            logger.warning("无有效数据进行异常值检测")
            return

        # 1. 绝对阈值法
        outliers_physical = self._detect_physical_outliers(extreme_threshold)
        self.outliers.extend(outliers_physical)

        # 2. 3σ准则
        if method in ['3sigma', 'all']:
            outliers_3sigma = self._detect_3sigma_outliers(valid_values)
            self.outliers.extend(outliers_3sigma)

        # 3. 孤立尖峰检测
        outliers_spike = self._detect_isolated_spikes()
        self.outliers.extend(outliers_spike)

        # 去重
        unique_outliers = {}
        for outlier in self.outliers:
            idx = outlier['index']
            if idx not in unique_outliers:
                unique_outliers[idx] = outlier
            else:
                # 合并类型
                unique_outliers[idx]['type'] += f", {outlier['type']}"

        self.outliers = list(unique_outliers.values())

        # 更新质量标记
        for outlier in self.outliers:
            self.quality_flags[outlier['index']] = 2

        self.quality_report['outliers_count'] = len(self.outliers)

        logger.info(f"异常值检测完成: 发现 {len(self.outliers)} 个异常点")

        if self.outliers:
            logger.info(f"异常值类型统计:")
            types = {}
            for outlier in self.outliers:
                for t in outlier['type'].split(', '):
                    types[t] = types.get(t, 0) + 1
            for t, count in types.items():
                logger.info(f"  {t}: {count} 个")

    def _detect_physical_outliers(self, extreme_threshold=200.0):
        """检测物理异常值(负值和超历史极值)

        Parameters:
        -----------
        extreme_threshold : float
            极端降雨阈值(mm/h)
        """
        outliers = []

        # 负值检测
        negative_mask = self.values < 0
        for idx in np.where(negative_mask)[0]:
            outliers.append({
                'index': int(idx),
                'value': float(self.values[idx]),
                'time': self.timestamps[idx],
                'type': 'negative'
            })

        # 超历史极值检测
        extreme_mask = self.values > extreme_threshold
        for idx in np.where(extreme_mask)[0]:
            outliers.append({
                'index': int(idx),
                'value': float(self.values[idx]),
                'time': self.timestamps[idx],
                'type': 'extreme'
            })

        return outliers

    def _detect_3sigma_outliers(self, valid_values):
        """3σ准则检测"""
        outliers = []

        mean = np.mean(valid_values)
        std = np.std(valid_values)
        threshold = 3 * std

        for idx, value in enumerate(self.values):
            if not np.isnan(value):
                if abs(value - mean) > threshold:
                    outliers.append({
                        'index': idx,
                        'value': float(value),
                        'time': self.timestamps[idx],
                        'type': '3sigma',
                        'z_score': float((value - mean) / std)
                    })

        return outliers

    def _detect_isolated_spikes(self):
        """检测孤立尖峰异常"""
        outliers = []

        for i in range(1, len(self.values) - 1):
            current = self.values[i]
            prev = self.values[i-1]
            next_val = self.values[i+1]

            if np.isnan(current) or np.isnan(prev) or np.isnan(next_val):
                continue

            # 判据1: 当前值远大于前后值
            if current > 50 and prev < 1 and next_val < 1:
                outliers.append({
                    'index': i,
                    'value': float(current),
                    'time': self.timestamps[i],
                    'type': 'isolated_spike'
                })

            # 判据2: 当前值与前后值之差异常大
            elif abs(current - prev) > 30 and abs(current - next_val) > 30:
                outliers.append({
                    'index': i,
                    'value': float(current),
                    'time': self.timestamps[i],
                    'type': 'sudden_jump'
                })

        return outliers

    def interpolate_missing(self, method='linear'):
        """
        缺测数据插补

        Parameters:
        -----------
        method : str
            插补方法: 'linear', 'spline', 'forward_fill'
        """
        logger.info(f"执行缺测数据插补(方法: {method})...")

        # 找到所有缺测点
        missing_mask = np.isnan(self.values)
        missing_count = np.sum(missing_mask)

        if missing_count == 0:
            logger.info("无缺测数据,无需插补")
            return

        # 创建Series便于插值
        series = pd.Series(self.values, index=self.timestamps)

        # 执行插值
        if method == 'linear':
            series_interpolated = series.interpolate(method='linear', limit=48)
        elif method == 'spline':
            series_interpolated = series.interpolate(method='spline', order=3, limit=48)
        elif method == 'forward_fill':
            series_interpolated = series.ffill(limit=6)
        else:
            logger.warning(f"未知插补方法: {method},使用linear")
            series_interpolated = series.interpolate(method='linear', limit=48)

        # 更新数据
        interpolated_count = np.sum(missing_mask & ~series_interpolated.isna())
        self.values = series_interpolated.values

        # 更新质量标记(插补点标记为0-正常)
        self.quality_flags[missing_mask & ~series_interpolated.isna()] = 0

        logger.info(f"插补完成: {interpolated_count}/{missing_count} 个缺测点")

        remaining_missing = np.sum(np.isnan(self.values))
        if remaining_missing > 0:
            logger.warning(f"⚠️ 仍有 {remaining_missing} 个点无法插补(超过限制长度)")

    def split_by_water_year(self, start_month=1, start_day=1, missing_threshold=0.10):
        """
        按水文年度划分

        Parameters:
        -----------
        start_month : int
            水文年度起始月份
        start_day : int
            水文年度起始日
        missing_threshold : float
            缺测率阈值,超过此值的年份将被排除

        Returns:
        --------
        list of dict
            有效水文年度列表
        """
        logger.info(f"按水文年度划分(起始: {start_month}月{start_day}日)...")

        if not self.timestamps:
            logger.warning("无数据进行年度划分")
            return []

        # 确定年份范围
        start_year = self.timestamps[0].year
        end_year = self.timestamps[-1].year

        water_years = []

        for year in range(start_year, end_year + 1):
            # 水文年度起止时间
            year_start = datetime(year, start_month, start_day)
            try:
                year_end = datetime(year + 1, start_month, start_day) - timedelta(hours=1)
            except ValueError:
                year_end = datetime(year + 1, 12, 31, 23, 0, 0)

            # 提取该年度数据
            mask = [(t >= year_start and t <= year_end) for t in self.timestamps]
            if not any(mask):
                continue

            year_data = self.values[mask]
            year_times = [t for i, t in enumerate(self.timestamps) if mask[i]]
            year_flags = self.quality_flags[mask]

            # 计算缺测率
            expected_hours = (year_end - year_start).total_seconds() / 3600 + 1
            actual_hours = len(year_data)
            missing_hours = expected_hours - actual_hours + np.sum(np.isnan(year_data))
            missing_rate = missing_hours / expected_hours if expected_hours > 0 else 1.0

            # 判断是否有效
            if missing_rate < missing_threshold:
                water_years.append({
                    'year': year,
                    'start': year_start,
                    'end': year_end,
                    'timestamps': year_times,
                    'values': year_data,
                    'quality_flags': year_flags,
                    'missing_rate': missing_rate,
                    'valid': True
                })
            else:
                logger.warning(
                    f"⚠️ {year}水文年度缺测率 {missing_rate*100:.1f}% "
                    f"超过阈值 {missing_threshold*100:.0f}%,已排除"
                )

        logger.info(f"水文年度划分完成: 有效年份 {len(water_years)} 年")

        return water_years
