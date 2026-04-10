from sqlmodel import create_engine, Session
from dotenv import load_dotenv
import os
from app.config import Config

# Connection pool settings to prevent AWS RDS from dropping idle connections
engine = create_engine(
    Config.POSTGRESQL_CONNECTION_STRING,
    pool_pre_ping=True,        # Test connection before using it
    pool_recycle=300,          # Recycle connections every 5 minutes
    pool_size=5,               # Keep 5 connections in pool
    max_overflow=10,           # Allow 10 extra connections if needed
    pool_timeout=30,           # Wait 30s for a connection before error
)

def get_session():
    with Session(engine) as session:
        yield session

engine_affiliated = create_engine(
    Config.AFFILIATE_POSTGRESQL_CONNECTION_STRING,
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
)

def get_session_affiliated():
    with Session(engine_affiliated) as session:
        yield session