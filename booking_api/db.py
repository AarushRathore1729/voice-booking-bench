import os

def connect():
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(os.environ.get("DATABASE_URL", "postgresql://bench:localbench@127.0.0.1:5433/bench"), row_factory=dict_row)
