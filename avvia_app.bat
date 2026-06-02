@echo off
title AI Shopping Lab - Accademia IT
cd /d "%~dp0"
echo.
echo  ============================================
echo   AI SHOPPING LAB - Accademia IT
echo  ============================================
echo.
echo  Avvio in corso...
echo  Apri il browser su: http://127.0.0.1:8501
echo.
echo  (Chiudi questa finestra per fermare il server)
echo  ============================================
echo.
python -m streamlit run ui/streamlit_app.py
pause
