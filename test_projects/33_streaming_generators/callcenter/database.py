import os

import pymysql


class Cursor:
    def __init__(self, database: str = "calls"):
        self.database = database

    def __enter__(self):
        self.connection = pymysql.connect(host=os.getenv("DB_HOST", "mysql"), database=self.database)
        self.cursor = self.connection.cursor()
        return self.cursor

    def __exit__(self, kind, value, traceback):
        self.cursor.close()
        self.connection.close()
