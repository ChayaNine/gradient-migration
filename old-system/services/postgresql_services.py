import os
import psycopg2
import pandas as pd
from datetime import datetime
from sqlalchemy import create_engine
from dotenv import load_dotenv
import traceback


load_dotenv()
POSTGRESQL_CONNECTION_STRING = os.getenv("POSTGRESQL_CONNECTION_STRING")


class PostgresqlService():
    def __init__(self):
        self.engine = create_engine(POSTGRESQL_CONNECTION_STRING)

    def fetch_data_from_db(self, table_name: str):
        df = pd.read_sql(f'SELECT * FROM "{table_name}";', self.engine)
        return df

    def save_data_to_db(self, data, table_name: str, if_exists: str = "append"):
        try:
            df = self.check_data(data)
            df.to_sql(table_name, self.engine, if_exists=if_exists, index=False)
        except Exception as error:
            raise Exception("Error while saving data to db", error)


    def update_data_to_db(self, data, table_name: str, check_column: str = "user_id", fillna: bool = False):
        try:
            df_data = self.fetch_data_from_db(table_name=table_name)
            df = self.check_data(data)

            exist_df = df_data[df_data[check_column] == df[check_column].iloc[0]].reset_index(drop=True)
            if len(exist_df) != 0 and fillna:
                df = df.fillna("")
                exist_df = exist_df.fillna("")

                for col in df.columns:
                    df[col] = df[col].apply(lambda x: x if x != "" else exist_df[col].iloc[0])

            df_data = df_data[df_data[check_column] != df[check_column].iloc[0]]
            df_data = pd.concat([df_data, df])
            df_data.to_sql(table_name, self.engine, if_exists="replace", index=False)
        except Exception as error:
            raise Exception("Error while updating data to db", error)


    def delete_data_in_db(self, value, column, table_name: str):
        try:
            df_data = self.fetch_data_from_db(table_name=table_name)
            df_data = df_data[df_data[column] != value]
            df_data.to_sql(table_name, self.engine, if_exists="replace", index=False)
        except Exception as error:
            raise Exception("Error while updating data to db", error)

    def truncate_table(self, table_name: str):
        try:
            with self.engine.connect() as conn:
                conn.execute(f'TRUNCATE TABLE "{table_name}" RESTART IDENTITY;')
        except Exception as error:
            raise Exception("Error while truncating table", error)


    def check_data(self, data):
        if isinstance(data, dict):
            for k, v in data.items():
                if not isinstance(v, list):
                    data[k] = [v]
            df = pd.DataFrame(data)
        elif isinstance(data, pd.DataFrame):
            df = data
        else:
            raise Exception("Data type is not supported(dict or pd.DataFrame) given data type: {}".format(type(data)))
        return df
