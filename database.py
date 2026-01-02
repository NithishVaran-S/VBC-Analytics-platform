import pymssql

class Database:
    """
    Handles connection to the Azure SQL database.
    Opens a new connection for each query (safer for Flask apps).
    """
    def __init__(self):
        self.server = "flight-sql-server-123.database.windows.net"
        self.user = "sqladmin@flight-sql-server-123"
        self.password = "Yuvan2004."
        self.database = "flightdb"

    def get_connection(self):
        """Always return a new connection (avoids stale/closed connections)."""
        try:
            return pymssql.connect(
                server=self.server,
                user=self.user,
                password=self.password,
                database=self.database
            )
        except pymssql.exceptions.OperationalError as e:
            print(f"DATABASE CONNECTION FAILED: {e}")
            raise

    def execute_query(self, query, params=None, fetchone=False):
        """Executes a SQL query and returns results."""
        conn = self.get_connection()
        try:
            with conn.cursor(as_dict=True) as cursor:
                cursor.execute(query, params or ())
                if fetchone:
                    result = cursor.fetchone()
                else:
                    result = cursor.fetchall()

                # Commit if modifying data
                if query.strip().upper().startswith(('INSERT', 'UPDATE', 'DELETE')):
                    conn.commit()

                return result
        except Exception as e:
            conn.rollback()
            print(f"QUERY FAILED: {e}")
            raise
        finally:
            conn.close()
