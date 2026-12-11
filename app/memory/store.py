
import sqlite3
from pathlib import Path


class MemoryStore:
    def __init__(self):
        project_root = Path(__file__).resolve().parents[2]
        self.db_path = project_root / "jarvis_memory.db"

        self.create_table()

    def connect(self):
        return sqlite3.connect(self.db_path)

    def create_table(self):
        with self.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def add_memory(self, content):
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO memories (content) VALUES (?)",
                (content,)
            )
            return cursor.rowcount > 0

    def get_memories(self):
        with self.connect() as connection:
            cursor = connection.execute(
                "SELECT id, content FROM memories ORDER BY id"
            )
            return cursor.fetchall()

    def set_preferred_name(self, name):
        with self.connect() as connection:
            connection.execute("""
                DELETE FROM memories
                WHERE content LIKE 'The user prefers to be called %'
            """)

            connection.execute(
                "INSERT INTO memories (content) VALUES (?)",
                (f"The user prefers to be called {name}.",)
            )

    def get_preferred_name(self):
        with self.connect() as connection:
            cursor = connection.execute("""
                SELECT content FROM memories
                WHERE content LIKE 'The user prefers to be called %'
                ORDER BY id DESC
                LIMIT 1
            """)

            result = cursor.fetchone()

            if result:
                prefix = "The user prefers to be called "
                return result[0][len(prefix):].rstrip(".")

            return None

    def clear_memories(self):
        with self.connect() as connection:
            connection.execute("DELETE FROM memories")
