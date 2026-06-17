@echo off
REM ============================================
REM mHand to LinkerHand Dashboard 环境安装脚本
REM ============================================

echo.
echo ========================================
echo   mHand to LinkerHand Dashboard 安装
echo ========================================
echo.

REM 检查conda是否可用
where conda >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [错误] 未检测到conda，请先安装Anaconda或Miniconda
    echo 下载地址: https://docs.conda.io/en/latest/miniconda.html
    pause
    exit /b 1
)

echo [1/4] 创建conda环境 mhand_linkerhand (Python 3.10)...
call conda create -n mhand_linkerhand python=3.10 -y

echo.
echo [2/4] 激活环境...
call conda activate mhand_linkerhand

echo.
echo [3/4] 安装conda包...
call conda install -n mhand_linkerhand pyqt=5.15 numpy scipy pyyaml -y

echo.
echo [4/4] 安装pip包...
call pip install pybullet python-can python-can-candle pyserial minimalmodbus pymodbus

echo.
echo ========================================
echo   安装完成！
echo ========================================
echo.
echo 使用方法:
echo   1. 激活环境: conda activate mhand_linkerhand
echo   2. 运行程序: python dashboard.py
echo.
pause
