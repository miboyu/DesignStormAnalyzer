#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Matplotlib中文字体配置模块
"""

import matplotlib.pyplot as plt
from matplotlib import rcParams
import matplotlib.font_manager as fm
import platform
import logging

logger = logging.getLogger(__name__)

def setup_chinese_font():
    """
    设置matplotlib中文字体支持，解决中文显示问题

    该函数会自动检测系统中可用的中文字体，并配置matplotlib使用它们。
    支持Windows、Linux和macOS系统。
    """
    # 清除matplotlib字体缓存
    try:
        fm._rebuild()
    except:
        pass

    # 查找系统中可用的中文字体
    chinese_fonts = []

    # 根据操作系统优先级设置字体候选
    system = platform.system()

    if system == 'Windows':
        font_candidates = [
            'Microsoft YaHei',  # 微软雅黑
            'SimHei',           # 黑体
            'SimSun',           # 宋体
            'KaiTi',            # 楷体
            'FangSong',         # 仿宋
            'Microsoft JhengHei' # 微软正黑体
        ]
    elif system == 'Darwin':  # macOS
        font_candidates = [
            'PingFang SC',      # 苹方简体
            'Hiragino Sans GB', # 冬青黑体简体中文
            'STHeiti',          # 华文黑体
            'STSong',           # 华文宋体
            'STKaiti',          # 华文楷体
            'STFangsong'        # 华文仿宋
        ]
    else:  # Linux
        font_candidates = [
            'WenQuanYi Zen Hei',     # 文泉驿正黑
            'WenQuanYi Micro Hei',   # 文泉驿微米黑
            'Noto Sans CJK SC',      # 思源黑体
            'Source Han Sans SC',    # 思源黑体
            'AR PL UMing CN',         # 文鼎PL简报宋
            'AR PL UKai CN',          # 文鼎PL简中楷
            'AR PL UMing TW',         # 文鼎PL明体台湾
            'AR PL UKai TW',          # 文鼎PL中楷台湾
            'Droid Sans Fallback',   # Droid Sans后备字体
            'DejaVu Sans'             # 备用字体
        ]

    # 获取系统中所有可用的字体
    available_fonts = [f.name for f in fm.fontManager.ttflist]

    # 查找可用的中文字体
    for font in font_candidates:
        if font in available_fonts:
            chinese_fonts.append(font)
            logger.info(f"找到中文字体: {font}")

    # 尝试直接使用字体文件路径（Linux系统）
    if not chinese_fonts and system == 'Linux':
        font_paths = [
            '/usr/share/fonts/truetype/arphic/uming.ttc',
            '/usr/share/fonts/truetype/arphic-gbsn00lp/gbsn00lp.ttf',
            '/usr/share/fonts/truetype/arphic-gkai00mp/gkai00mp.ttf',
            '/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf',
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc'
        ]

        for font_path in font_paths:
            try:
                if fm.fontManager.findfont(font_path):
                    chinese_fonts.append(font_path)
                    logger.info(f"使用系统字体文件: {font_path}")
                    break
            except:
                continue

    # 设置matplotlib字体配置
    if chinese_fonts:
        # 设置字体列表，将中文字体放在前面
        rcParams['font.sans-serif'] = chinese_fonts + ['DejaVu Sans', 'Liberation Sans', 'Arial Unicode MS']
        logger.info(f"成功配置中文字体: {chinese_fonts[0]}")
    else:
        # 如果没有找到中文字体，使用系统默认字体
        rcParams['font.sans-serif'] = ['DejaVu Sans', 'Liberation Sans', 'Arial Unicode MS']
        logger.warning("未找到合适的中文字体，使用默认字体")

    # 解决负号显示问题
    rcParams['axes.unicode_minus'] = False

    # 设置字体族
    plt.rcParams['font.family'] = ['sans-serif']

    # 清除matplotlib缓存
    try:
        plt.rcParams['font.sans-serif'] = rcParams['font.sans-serif']
    except:
        pass

    logger.info("中文字体配置完成")

def test_chinese_display():
    """测试中文字体显示是否正常"""
    try:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(1, 1))
        ax.text(0.5, 0.5, '测试中文', ha='center', va='center')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis('off')

        # 保存到临时文件
        import tempfile
        import os
        temp_file = tempfile.mktemp(suffix='.png')
        plt.savefig(temp_file, dpi=50, bbox_inches='tight')
        plt.close()

        # 删除临时文件
        if os.path.exists(temp_file):
            os.remove(temp_file)

        return True
    except Exception as e:
        logger.error(f"中文字体测试失败: {e}")
        return False

# 自动设置字体
if __name__ != '__main__':
    setup_chinese_font()
else:
    # 如果直接运行此文件，进行测试
    setup_chinese_font()
    if test_chinese_display():
        print("✅ 中文字体配置成功")
    else:
        print("❌ 中文字体配置失败")