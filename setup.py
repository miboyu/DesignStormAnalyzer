#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
安装脚本
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="rainfall-frequency-analysis",
    version="1.0.0",
    author="miboyu",
    author_email="miboyu@yeah.net",
    description="基于逐小时降雨数据的场次暴雨频率分析算法",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/miboyu/DesignStormAnalyzer",
    project_urls={
        "Bug Reports": "https://github.com/miboyu/DesignStormAnalyzer/issues",
        "Source": "https://github.com/miboyu/DesignStormAnalyzer",
    },
    packages=find_packages(),
    include_package_data=True,
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Development Status :: 4 - Beta",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Hydrology",
    ],
    python_requires='>=3.8,<4.0',
    install_requires=[
        'numpy>=1.21.0',
        'scipy>=1.7.0',
        'pandas>=1.3.0',
        'openpyxl>=3.0.0',
        'xlrd>=2.0.0',
        'matplotlib>=3.4.0',
        'pyyaml>=5.4.0',
        'python-dateutil>=2.8.0',
    ],
    # 移除console_scripts，因为main.py现在在根目录
    # 如果需要命令行入口，建议直接使用: python main.py
)
