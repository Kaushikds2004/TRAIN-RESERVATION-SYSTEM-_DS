import mysql.connector
from mysql.connector import Error


def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Dsk@2798",
            database="train_reservation",
            port=3306
        )

        if connection.is_connected():
            return connection

    except Error as error:
        print("MySQL connection error:", error)

    return None


if __name__ == "__main__":
    connection = get_db_connection()

    if connection:
        print("MySQL connected successfully!")
        print("Database: train_reservation")
        connection.close()
    else:
        print("MySQL connection failed.")