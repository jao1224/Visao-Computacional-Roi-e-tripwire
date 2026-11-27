# api/db.py — wrapper fino sobre db/config.py
import psycopg2
from db.config import get_dsn

def get_conn():
    return psycopg2.connect(get_dsn())
