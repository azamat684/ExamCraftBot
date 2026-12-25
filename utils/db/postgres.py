from typing import Union

import asyncpg
from asyncpg import Connection
from asyncpg.pool import Pool

from data import config
import os

class Database:
    def __init__(self):
        self.pool: Union[Pool, None] = None
        
    async def create(self):
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            self.pool = await asyncpg.create_pool(dsn=database_url)
        else:
            self.pool = await asyncpg.create_pool(
                user=config.DB_USER,
                password=config.DB_PASS,
                host=config.DB_HOST,
                database=config.DB_NAME,
            )

    async def execute(
        self,
        command,
        *args,
        fetch: bool = False,
        fetchval: bool = False,
        fetchrow: bool = False,
        execute: bool = False,
    ):
        
        async with self.pool.acquire() as connection:
            connection: Connection
            async with connection.transaction():
                if fetch:
                    result = await connection.fetch(command, *args)
                elif fetchval:
                    result = await connection.fetchval(command, *args)
                elif fetchrow:
                    result = await connection.fetchrow(command, *args)
                elif execute:
                    result = await connection.execute(command, *args)
            return result

    async def create_table_users(self):
        sql = """
        CREATE TABLE IF NOT EXISTS Users (
        id SERIAL PRIMARY KEY,
        full_name VARCHAR(255) NOT NULL,
        username varchar(255) NULL,
        telegram_id BIGINT NOT NULL UNIQUE,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        is_banned BOOLEAN NOT NULL DEFAULT FALSE
        );
        """

        await self.execute(sql, execute=True)
        await self.execute(
            "ALTER TABLE Users ADD COLUMN IF NOT EXISTS is_banned BOOLEAN NOT NULL DEFAULT FALSE",
            execute=True,
        )

    async def create_table_activity_logs(self):
        sql = """
        CREATE TABLE IF NOT EXISTS ActivityLogs (
        id SERIAL PRIMARY KEY,
        action_type VARCHAR(50), -- e.g., 'message_sent'
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        await self.execute(sql, execute=True)
    
    
    @staticmethod
    def format_args(sql, parameters: dict):
        sql += " AND ".join(
            [f"{item} = ${num}" for num, item in enumerate(parameters.keys(), start=1)]
        )
        return sql, tuple(parameters.values())

    async def add_user(self, full_name, username, telegram_id):
        sql = "INSERT INTO users (full_name, username, telegram_id) VALUES($1, $2, $3) returning *"
        return await self.execute(sql, full_name, username, telegram_id, fetchrow=True)

    async def select_all_users(self):
    # This generates a virtual column 'row_id' that counts 1, 2, 3...
    # It orders them by the original database ID so the oldest users stay at the top.
        sql = """
            SELECT ROW_NUMBER() OVER (ORDER BY id) as row_id, 
                full_name, 
                username, 
                telegram_id 
            FROM Users
            """
        return await self.execute(sql, fetch=True)

    async def select_user(self, **kwargs):
        sql = "SELECT * FROM Users WHERE "
        sql, parameters = self.format_args(sql, parameters=kwargs)
        return await self.execute(sql, *parameters, fetchrow=True)

    async def count_users(self):
        sql = "SELECT COUNT(*) FROM Users"
        return await self.execute(sql, fetchval=True)

    async def update_user_username(self, username, telegram_id):
        sql = "UPDATE Users SET username=$1 WHERE telegram_id=$2"
        return await self.execute(sql, username, telegram_id, execute=True)

    async def delete_users(self):
        await self.execute("DELETE FROM Users WHERE TRUE", execute=True)

    async def drop_users(self):
        await self.execute("DROP TABLE Users", execute=True)

    async def get_stats(self):
    # Total number of users
        total_users = await self.execute("SELECT COUNT(*) FROM Users", fetchval=True)
        # Count messages sent in the last 24 hours
        total_messages_24h = await self.execute(
            "SELECT COUNT(*) FROM ActivityLogs WHERE created_at > NOW() - INTERVAL '1 day'", 
            fetchval=True
        )

        active_24h = await self.execute(
            "SELECT COUNT(*) FROM Users WHERE last_seen > NOW() - INTERVAL '1 day'", 
            fetchval=True
        )
        # Optional: Users who joined today (requires a 'created_at' column)
        # If you don't have a timestamp column, we'll just show the total for now.
        
        return {
            "total": total_users,
            "messages_24h": total_messages_24h,
            "active_24h": active_24h
        }

    async def find_user(self, query: str):
        """Find a user by Telegram ID or @username."""
        if query.isdigit():
            sql = "SELECT * FROM users WHERE telegram_id = $1"
            return await self.execute(sql, int(query), fetchrow=True)
        username = query.lstrip("@")
        sql = "SELECT * FROM users WHERE LOWER(username) = LOWER($1)"
        return await self.execute(sql, username, fetchrow=True)

    async def set_ban_status(self, telegram_id: int, is_banned: bool):
        sql = "UPDATE users SET is_banned = $1 WHERE telegram_id = $2"
        return await self.execute(sql, is_banned, telegram_id, execute=True)

    async def is_user_banned(self, telegram_id: int) -> bool:
        sql = "SELECT is_banned FROM users WHERE telegram_id = $1"
        result = await self.execute(sql, telegram_id, fetchval=True)
        return bool(result)
