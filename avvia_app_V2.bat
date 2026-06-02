@echo off
title AI Shopping Lab V2 (foto reali scarpe+occhiali) - Accademia IT
cd /d "%~dp0"
set CATALOG_PATH=products_v2.json
echo.
echo  ============================================
echo   AI SHOPPING LAB - V2 (foto reali)
echo  ============================================
echo.
echo  Catalogo:  products_v2.json
echo  Apri il browser su: http://127.0.0.1:8502
echo.
echo  (V1 e V2 possono girare insieme: V1=8501, V2=8502)
echo  (Chiudi questa finestra per fermare il server)
echo  ============================================
echo.
python -m streamlit run ui/streamlit_app.py --server.port=8502
pause
