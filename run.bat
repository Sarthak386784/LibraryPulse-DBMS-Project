@echo off
pip install -r requirements.txt
python db_setup.py
start http://127.0.0.1:5000
python app.py
