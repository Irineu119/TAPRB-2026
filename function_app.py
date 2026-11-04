import azure.functions as func
from azure.storage.blob import BlobClient
import csv
import datetime
import io
import logging
import os
import pyodbc

tabelas = [
    "analista",
    "categoria",
    "chamado",
    "chamado_sla",
    "chamado_status_historico",
    "cliente_organizacao",
    "csat_avaliacao",
    "fila",
    "sla",
    "solicitante"
]

def extract_from_table(tableName):
    host = os.getenv("HOST")
    banco = os.getenv("DATABASE")
    usuario = os.getenv("USER")
    senha = os.getenv("PASSWORD")
    
    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={host};"
        f"DATABASE={banco};"
        f"UID={usuario};"
        f"PWD={senha};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=30;"
    )

    ret = []
    try:
        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()

        cursor.execute(f"SELECT * FROM itsm.{tableName}")
        for row in cursor.fetchall():
            ret.append(row)
    except Exception as e:
        logging.info(e)

    return cursor.description, ret

def rows_to_csv(desc, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(x[0] for x in desc)
    for row in rows:
        writer.writerow(row)

    return output.getvalue()

app = func.FunctionApp()

@app.timer_trigger(schedule="0 */30 * * * *", arg_name="myTimer", run_on_startup=False,
              use_monitor=False)
def extract_all_to_csv(myTimer: func.TimerRequest) -> None:
    for tabela in tabelas:
        desc, rows = extract_from_table(tabela)
        csv_str = rows_to_csv(desc, rows)

        now = datetime.datetime.now()
        blob_name = f"itsm/{tabela}/ano={now.year}/mes={now.month}/dia={now.day}/{tabela}_{int(now.timestamp())}.csv"
        blob = BlobClient.from_connection_string(os.getenv("ConnectionStringStorage"), "bronze", blob_name)
        blob.upload_blob(csv_str)
