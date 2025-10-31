#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P-III型分布模型
"""

import numpy as np
import logging
from scipy import interpolate

logger = logging.getLogger(__name__)


class Pearson3Distribution:
    """P-III分布模型"""

    def __init__(self):
        self.mean = None  # 均值
        self.cv = None  # 变差系数
        self.cs = None  # 偏态系数
        self.std = None  # 标准差
        self.phi_table = None  # 模比系数表
        self.goodness_of_fit = {}  # 拟合检验结果

        # 加载模比系数表
        self._load_phi_table()

    def _load_phi_table(self):
        """加载P-III型分布模比系数表"""
        # P-III型分布模比系数表(节选)
        # 行: 超越概率P(%), 列: 偏态系数Cs

        # 超越概率P(%)
        P_values = np.array([
            0.01, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0,
            20.0, 30.0, 50.0, 70.0, 80.0, 90.0, 95.0, 98.0, 99.0
        ]) / 100  # 转换为小数

        # 偏态系数Cs
        Cs_values = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0])

        # 模比系数Φ值矩阵 [P_index, Cs_index]
        phi_matrix = np.array([
            # Cs=0.0, 0.5,  1.0,  1.5,  2.0,  2.5,  3.0,  3.5,  4.0
            [4.75, 5.19, 5.58, 5.92, 6.22, 6.49, 6.73, 6.95, 7.15],  # P=0.01%
            [3.72, 4.01, 4.27, 4.50, 4.70, 4.88, 5.04, 5.19, 5.32],  # P=0.1%
            [3.54, 3.80, 4.04, 4.25, 4.44, 4.61, 4.76, 4.90, 5.02],  # P=0.2%
            [3.29, 3.51, 3.71, 3.89, 4.05, 4.19, 4.32, 4.44, 4.54],  # P=0.5%
            [2.33, 2.69, 3.00, 3.27, 3.52, 3.73, 3.93, 4.11, 4.27],  # P=1%
            [2.05, 2.33, 2.58, 2.79, 2.99, 3.16, 3.32, 3.46, 3.59],  # P=2%
            [1.64, 1.81, 1.96, 2.09, 2.21, 2.32, 2.42, 2.51, 2.59],  # P=5%
            [1.28, 1.37, 1.45, 1.52, 1.59, 1.65, 1.70, 1.75, 1.80],  # P=10%
            [0.84, 0.85, 0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92],  # P=20%
            [0.52, 0.51, 0.50, 0.49, 0.48, 0.47, 0.47, 0.46, 0.46],  # P=30%
            [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # P=50%
            [-0.52, -0.53, -0.54, -0.55, -0.56, -0.57, -0.58, -0.59, -0.60],  # P=70%
            [-0.84, -0.88, -0.92, -0.95, -0.99, -1.02, -1.05, -1.08, -1.10],  # P=80%
            [-1.28, -1.38, -1.47, -1.56, -1.64, -1.71, -1.78, -1.84, -1.90],  # P=90%
            [-1.64, -1.81, -1.96, -2.10, -2.23, -2.35, -2.46, -2.57, -2.66],  # P=95%
            [-2.05, -2.33, -2.58, -2.81, -3.02, -3.22, -3.40, -3.57, -3.73],  # P=98%
            [-2.33, -2.69, -3.00, -3.29, -3.55, -3.79, -4.01, -4.21, -4.40],  # P=99%
        ])

        self.phi_table = {
            'P_values': P_values,
            'Cs_values': Cs_values,
            'phi_matrix': phi_matrix
        }

    def fit(self, data, cs_cv_ratio=3.5, method='moments'):
        """
        参数估计

        Parameters:
        -----------
        data : np.ndarray
            年最大值序列
        cs_cv_ratio : float
            Cs/Cv比值
        method : str
            参数估计方法
        """
        if len(data) == 0:
            raise ValueError("数据为空,无法拟合!")

        n = len(data)

        if n == 0:
            raise ValueError("数据序列不能为空")

        if n < 3:
            logger.warning(f"⚠️ 数据点数量不足({n}个)，使用经验关系法进行参数估计")
            method = 'empirical'

        # 一阶矩(均值)
        self.mean = np.mean(data)

        if self.mean == 0:
            raise ValueError("数据均值为0，无法计算变差系数")

        # 二阶中心矩(方差和标准差)
        self.std = np.std(data, ddof=1) if n > 1 else 0.0

        # 变差系数 (避免除零错误)
        self.cv = self.std / self.mean if self.std > 0 else 0.01

        # 偏态系数
        if method == 'moments' and n >= 3:
            # 直接计算三阶矩，需要至少3个数据点
            if self.std > 0:
                self.cs = (n / ((n-1) * (n-2))) * np.sum((data - self.mean)**3) / (self.std**3)
            else:
                self.cs = cs_cv_ratio * self.cv  # 标准差为0时使用经验关系
        else:
            # 经验关系或样本容量不足时使用经验关系
            self.cs = cs_cv_ratio * self.cv

        logger.info(
            f"参数估计完成: 均值={self.mean:.2f}, "
            f"标准差={self.std:.2f}, Cv={self.cv:.3f}, Cs={self.cs:.3f}"
        )

        # 合理性检验
        if not (0.1 <= self.cv <= 0.6):
            logger.warning(
                f"⚠️ Cv={self.cv:.3f} 超出常见范围[0.1, 0.6],请核查数据质量"
            )

    def get_phi(self, P, cs=None):
        """
        获取模比系数Φ_p

        Parameters:
        -----------
        P : float
            超越概率(0-1之间的小数)
        cs : float, optional
            偏态系数,默认使用self.cs

        Returns:
        --------
        float
            模比系数Φ_p
        """
        if cs is None:
            cs = self.cs

        P_values = self.phi_table['P_values']
        Cs_values = self.phi_table['Cs_values']
        phi_matrix = self.phi_table['phi_matrix']

        # 边界检查
        if P < P_values.min() or P > P_values.max():
            logger.warning(f"⚠️ P={P} 超出表格范围,结果可能不准确")

        cs = np.clip(cs, Cs_values.min(), Cs_values.max())

        # 双线性插值
        # 先对P方向插值
        phi_for_cs = []
        for j in range(len(Cs_values)):
            f_p = interpolate.interp1d(P_values, phi_matrix[:, j],
                                       kind='linear', fill_value='extrapolate')
            phi_for_cs.append(f_p(P))

        phi_for_cs = np.array(phi_for_cs)

        # 再对Cs方向插值
        f_cs = interpolate.interp1d(Cs_values, phi_for_cs,
                                     kind='linear', fill_value='extrapolate')
        phi_p = f_cs(cs)

        return float(phi_p)

    def quantile(self, P):
        """
        计算超越概率P对应的设计值

        Parameters:
        -----------
        P : float
            超越概率(0-1之间的小数)

        Returns:
        --------
        float
            设计雨量X_p
        """
        if self.mean is None or self.cv is None or self.cs is None:
            raise ValueError("分布未拟合,请先调用fit()方法!")

        # 获取模比系数
        phi_p = self.get_phi(P)

        # 计算设计值: X_p = mean * (1 + Cv * Φ_p)
        X_p = self.mean * (1 + self.cv * phi_p)

        return float(X_p)

    def compute_goodness_of_fit(self, observed_values, theoretical_values):
        """
        计算拟合优度

        Parameters:
        -----------
        observed_values : np.ndarray
            观测值(降序排列)
        theoretical_values : np.ndarray
            理论值

        Returns:
        --------
        dict
            拟合优度指标
        """
        if len(observed_values) != len(theoretical_values):
            raise ValueError("观测值和理论值数量不一致!")

        # 相关系数
        correlation_matrix = np.corrcoef(observed_values, theoretical_values)
        R = correlation_matrix[0, 1]

        # 均方根误差
        RMSE = np.sqrt(np.mean((observed_values - theoretical_values)**2))
        RMSE_percent = RMSE / np.mean(observed_values) * 100

        # 纳什效率系数
        numerator = np.sum((observed_values - theoretical_values)**2)
        denominator = np.sum((observed_values - np.mean(observed_values))**2)
        NSE = 1 - numerator / denominator if denominator > 0 else 0

        self.goodness_of_fit = {
            'R': float(R),
            'RMSE': float(RMSE),
            'RMSE_percent': float(RMSE_percent),
            'NSE': float(NSE)
        }

        return self.goodness_of_fit
