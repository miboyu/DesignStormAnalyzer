@echo off
REM Windows快速启动示例脚本

echo ========================================
echo 暴雨频率分析程序 - 快速启动示例
echo ========================================
echo.

REM 获取脚本所在目录和项目根目录
set SCRIPT_DIR=%~dp0
set PROJECT_ROOT=%SCRIPT_DIR%..

REM 检查Python环境
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 错误: 未找到Python,请先安装Python 3.8+
    pause
    exit /b 1
)

echo 检查依赖包...
pip install -r "%PROJECT_ROOT%requirements.txt" -q

echo.
echo 生成测试数据...
cd /d "%SCRIPT_DIR%"
python generate_test_data.py

echo.
echo ========================================
echo 运行频率分析...
echo ========================================
cd /d "%SCRIPT_DIR%"
set PYTHONPATH=%PROJECT_ROOT%;%PYTHONPATH%
python "%PROJECT_ROOT%\main.py" test_rainfall_data.xlsx --output ./results

echo.
echo ========================================
echo 分析完成!
echo ========================================
echo 成果文件保存在: ./results/
echo.
echo 主要成果文件:
echo   - 设计暴雨成果表.xlsx       (核心成果)
echo   - 频率曲线图.png            (频率曲线)
echo   - 设计值对比图.png          (对比图)
echo   - analysis_report.md        (技术报告)
echo.

pause
