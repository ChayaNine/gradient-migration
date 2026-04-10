from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import SQLModel
from sqlalchemy import inspect, text

from app.router import (
    brand_router,
    step_router,
    kol_router,
    line_router,
    cron_job_router,
    auth_router,
    kol_lines_admin_router,
)
from app.core.database import engine
from app.models import *  # Import all models to register them with SQLModel

import traceback
import warnings

warnings.filterwarnings("ignore")

app = FastAPI()

# Allow all CORS origins, methods, and headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods (GET, POST, etc.)
    allow_headers=["*"],  # Allow all headers
)

def create_tables_if_not_exist():
    """
    Create database tables if they don't exist.
    Only creates tables that are not already present in the database.
    """
    try:
        # Get list of existing tables
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names())
        
        # Get all SQLModel tables
        all_tables = set(SQLModel.metadata.tables.keys())
        
        # Find tables that need to be created
        tables_to_create = all_tables - existing_tables
        
        if tables_to_create:
            print(f"Creating missing tables: {', '.join(tables_to_create)}")
            
            # Create only the missing tables
            for table_name in tables_to_create:
                table = SQLModel.metadata.tables[table_name]
                table.create(engine, checkfirst=True)
            
            print(f"Successfully created {len(tables_to_create)} tables")
        else:
            print("All tables already exist, no new tables to create")
            
    except Exception as e:
        print(f"Error creating tables: {e}")
        # Don't raise the exception to prevent app startup failure
        # Just log the error and continue

@app.on_event("startup")
async def startup_event():
    """Initialize database tables on startup"""
    create_tables_if_not_exist()

app.include_router(brand_router)
app.include_router(step_router)
app.include_router(kol_router)
app.include_router(line_router)
app.include_router(cron_job_router)
app.include_router(auth_router)
app.include_router(kol_lines_admin_router)

@app.get("/")
def read_root():
    return {"message": "Gradient LineOA API"}


