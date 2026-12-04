import azure.functions as func
from azure.storage.blob import BlobClient
import csv
import datetime
import io
import logging
import os
import pyodbc

tabelas = [
    "fila",
    "categoria",
    "analista",
    "chamado",
    "chamado_sla",
    "chamado_status_historico",
    "cliente_organizacao",
    "csat_avaliacao",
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
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()

    cursor.execute(f"SELECT * FROM itsm.{tableName}")
    for row in cursor.fetchall():
        ret.append(row)

    return cursor.description, ret

def rows_to_csv(desc, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(x[0] for x in desc)
    for row in rows:
        writer.writerow(row)

    return output.getvalue()

app = func.FunctionApp()

@app.timer_trigger(schedule="0 0 0 */1 * *", arg_name="myTimer", run_on_startup=False,
              use_monitor=False)
def extract_all_to_csv(myTimer: func.TimerRequest) -> None:
    for tabela in tabelas:
        desc, rows = extract_from_table(tabela)
        csv_str = rows_to_csv(desc, rows)

        now = datetime.datetime.now()
        blob_name = f"itsm/{tabela}/ano={now.year}/mes={now.month}/dia={now.day}/{tabela}_{int(now.timestamp())}.csv"
        blob = BlobClient.from_connection_string(os.getenv("ConnectionStringStorage"), "bronze", blob_name)
        blob.upload_blob(csv_str)

@app.timer_trigger(schedule="0 0 0 */1 * *", arg_name="myTimer", run_on_startup=False,
              use_monitor=False)
def extract_all_to_db(myTimer: func.TimerRequest) -> None:
    host = os.getenv("HOST2")
    banco = os.getenv("DATABASE2")
    usuario = os.getenv("USER_VINICIUS")
    senha = os.getenv("PASSWORD_VINICIUS")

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

    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()

    for tabela in tabelas:
        cursor.execute(f"DELETE FROM itsm.{tabela}")
        desc, rows = extract_from_table(tabela)
        for row in rows:
            statement = f"INSERT INTO itsm.{tabela} ("
            for i, item in enumerate(desc):
                statement += item[0]
                statement += ", " if i != (len(desc) - 1) else ")"

            statement += " VALUES ("
            for i, item in enumerate(row):
                statement += "?"
                statement += ", " if i != (len(row) - 1) else ")"

            logging.info(statement)
            cursor.execute(statement, *row)

    conn.commit()
