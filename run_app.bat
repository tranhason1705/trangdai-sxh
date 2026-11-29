@echo off
REM Khoi chay phan mem (Windows). Yeu cau: da cai Python 3.11+ va thu vien (xem reports/CDC_V1_DEPLOYMENT_GUIDE.md)
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
REM Goi review (khong co workbook that): dung CSDL demo gia lap
if not exist data\raw\TrangDai_SXH_2020-2026.xlsx set CDC_SXH_DB=data\demo\cdc_sxh_demo.sqlite
if defined CDC_SXH_DB (
  if not exist %CDC_SXH_DB% python -m app.cli init --demo
) else (
  if not exist data\app\cdc_sxh.sqlite (
    echo Khoi tao co so du lieu lan dau...
    python -m app.cli init
  )
)
python -m streamlit run app\ui.py --server.port 8601 --server.headless true --browser.gatherUsageStats false
