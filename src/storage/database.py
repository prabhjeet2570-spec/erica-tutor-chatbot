import hashlib
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any, List

import asyncpg
from asyncpg import Pool


class Database:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.pool: Optional[Pool] = None
        
    async def connect(self) -> None:
        if self.pool is not None:
            print("Database pool already exists")
            return
            
        try:
            self.pool = await asyncpg.create_pool(
                host=self.config['host'],
                port=self.config['port'],
                database=self.config['database'],
                user=self.config['user'],
                password=self.config['password'],
                min_size=1,
                max_size=self.config.get('pool_size', 10),
                command_timeout=self.config.get('pool_timeout', 30)
            )
            print(f"Connected to database: {self.config['database']}")
        except Exception as e:
            print(f"Failed to connect to database: {e}")
            raise
    
    async def disconnect(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None
            print("Database connection pool closed")
    
    @asynccontextmanager
    async def acquire(self):
        if self.pool is None:
            raise RuntimeError("Database pool not initialized. Call connect() first.")
        
        async with self.pool.acquire() as connection:
            yield connection
    
    async def execute(self, query: str, *args) -> str:
        async with self.acquire() as conn:
            return await conn.execute(query, *args)
    
    async def fetch(self, query: str, *args) -> List[Dict[str, Any]]:
        async with self.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]
    
    async def fetchrow(self, query: str, *args) -> Optional[Dict[str, Any]]:
        async with self.acquire() as conn:
            row = await conn.fetchrow(query, *args)
            return dict(row) if row else None
    
    async def fetchval(self, query: str, *args):
        async with self.acquire() as conn:
            return await conn.fetchval(query, *args)


class RawContentStorage:
    def __init__(self, db: Database):
        self.db = db
    
    @staticmethod
    def compute_hash(content: str) -> str:
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    async def upsert_content(
        self,
        url: str,
        content_type: str,
        title: str,
        raw_content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        content_hash = self.compute_hash(raw_content)
        metadata = metadata or {}
        
        query = """
        INSERT INTO raw_content (url, content_type, title, raw_content, metadata, content_hash)
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (url) 
        DO UPDATE SET
            content_type = EXCLUDED.content_type,
            title = EXCLUDED.title,
            raw_content = EXCLUDED.raw_content,
            metadata = EXCLUDED.metadata,
            content_hash = EXCLUDED.content_hash,
            updated_at = CURRENT_TIMESTAMP
        RETURNING id
        """
        
        import json
        result = await self.db.fetchval(
            query,
            url,
            content_type,
            title,
            raw_content,
            json.dumps(metadata),
            content_hash
        )
        
        return result
    
    
    async def check_exists(self, url: str) -> bool:
        query = """
        SELECT EXISTS(SELECT 1 FROM raw_content WHERE url = $1)
        """
        return await self.db.fetchval(query, url)
    
    async def get_by_type(
        self,
        content_type: str,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        query = """
        SELECT * FROM raw_content 
        WHERE content_type = $1
        ORDER BY scraped_at DESC
        """
        
        if limit:
            query += f" LIMIT {limit}"
        
        return await self.db.fetch(query, content_type)
    
    async def get_all(
        self,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        query = """
        SELECT * FROM raw_content
        ORDER BY scraped_at DESC
        LIMIT $1 OFFSET $2
        """
        
        limit = limit or 1000
        return await self.db.fetch(query, limit, offset)
