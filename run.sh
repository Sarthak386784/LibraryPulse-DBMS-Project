#!/usr/bin/env bash
set -e
pip install -r requirements.txt
python3 db_setup.py
python3 app.py
