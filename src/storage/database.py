"""
Database connection and operations for Erica
Handles PostgreSQL connections and basic CRUD operations
"""
import hashlib
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any, List

import asyncpg
from asyncpg import Pool


class Database:
    """
    Async PostgreSQL database manager
    Handles connection pooling and common operations
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize database manager
        
        Args:
            config: Database configuration dict with keys:
                   host, port, database, user, password, pool_size, max_overflow
        """
        self.config = config
        self.pool: Optional[Pool] = None
        
    async def connect(self) -> None:
        """Create database connection pool"""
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
        """Close database connection pool"""
        if self.pool is not None:
            await self.pool.close()
            self.pool = None
            print("Database connection pool closed")
    
    @asynccontextmanager
    async def acquire(self):
        """
        Context manager for acquiring a connection from the pool
        
        Usage:
            async with db.acquire() as conn:
                result = await conn.fetch("SELECT * FROM table")
        """
        if self.pool is None:
            raise RuntimeError("Database pool not initialized. Call connect() first.")
        
        async with self.pool.acquire() as connection:
            yield connection
    
    async def execute(self, query: str, *args) -> str:
        """
        Execute a query that doesn't return rows
        
        Args:
            query: SQL query string
            *args: Query parameters
            
        Returns:
            Status string from database
        """
        async with self.acquire() as conn:
            return await conn.execute(query, *args)
    
    async def fetch(self, query: str, *args) -> List[Dict[str, Any]]:
        """
        Fetch multiple rows
        
        Args:
            query: SQL query string
            *args: Query parameters
            
        Returns:
            List of row dicts
        """
        async with self.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]
    
    async def fetchrow(self, query: str, *args) -> Optional[Dict[str, Any]]:
        """
        Fetch a single row
        
        Args:
            query: SQL query string
            *args: Query parameters
            
        Returns:
            Row dict or None
        """
        async with self.acquire() as conn:
            row = await conn.fetchrow(query, *args)
            return dict(row) if row else None
    
    async def fetchval(self, query: str, *args):
        """
        Fetch a single value
        
        Args:
            query: SQL query string
            *args: Query parameters
            
        Returns:
            Single value
        """
        async with self.acquire() as conn:
            return await conn.fetchval(query, *args)


class RawContentStorage:
    """
    Storage operations for raw scraped content
    Implements deduplication using content hashing
    """
    
    def __init__(self, db: Database):
        self.db = db
    
    @staticmethod
    def compute_hash(content: str) -> str:
        """
        Compute MD5 hash of content for deduplication
        
        Args:
            content: Content string to hash
            
        Returns:
            MD5 hash as hex string
        """
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    async def upsert_content(
        self,
        url: str,
        content_type: str,
        title: str,
        raw_content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Insert or update raw content with deduplication
        
        Args:
            url: URL of the content
            content_type: Type of content ('web', 'video', 'pdf', 'slide')
            title: Title of the content
            raw_content: Raw content text
            metadata: Optional metadata dict
            
        Returns:
            ID of the inserted/updated record
        """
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
    
    async def get_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve content by URL
        
        Args:
            url: URL to look up
            
        Returns:
            Content dict or None
        """
        query = """
        SELECT * FROM raw_content WHERE url = $1
        """
        return await self.db.fetchrow(query, url)
    
    async def get_by_id(self, content_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve content by ID
        
        Args:
            content_id: Content ID
            
        Returns:
            Content dict or None
        """
        query = """
        SELECT * FROM raw_content WHERE id = $1
        """
        return await self.db.fetchrow(query, content_id)
    
    async def check_exists(self, url: str) -> bool:
        """
        Check if content exists for given URL
        
        Args:
            url: URL to check
            
        Returns:
            True if content exists
        """
        query = """
        SELECT EXISTS(SELECT 1 FROM raw_content WHERE url = $1)
        """
        return await self.db.fetchval(query, url)
    
    async def check_hash_exists(self, content_hash: str) -> Optional[Dict[str, Any]]:
        """
        Check if content with given hash already exists (deduplication)
        
        Args:
            content_hash: Content hash to check
            
        Returns:
            Existing content dict or None
        """
        query = """
        SELECT * FROM raw_content WHERE content_hash = $1 LIMIT 1
        """
        return await self.db.fetchrow(query, content_hash)
    
    async def get_by_type(
        self,
        content_type: str,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all content of a specific type
        
        Args:
            content_type: Content type ('web', 'video', 'pdf', 'slide')
            limit: Optional limit on number of results
            
        Returns:
            List of content dicts
        """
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
        """
        Get all raw content with pagination
        
        Args:
            limit: Optional limit on number of results
            offset: Number of results to skip
            
        Returns:
            List of content dicts
        """
        query = """
        SELECT * FROM raw_content
        ORDER BY scraped_at DESC
        LIMIT $1 OFFSET $2
        """
        
        limit = limit or 1000
        return await self.db.fetch(query, limit, offset)
    
    async def delete_by_url(self, url: str) -> bool:
        """
        Delete content by URL
        
        Args:
            url: URL to delete
            
        Returns:
            True if deleted
        """
        query = """
        DELETE FROM raw_content WHERE url = $1
        """
        result = await self.db.execute(query, url)
        return "DELETE" in result
