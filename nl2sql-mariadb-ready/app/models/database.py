from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

# SQLAlchemy setup (for future ORM usage)
engine = create_async_engine(
    f"mysql+aiomysql://{settings.MARIADB_USER}:{settings.MARIADB_PASSWORD}@"
    f"{settings.MARIADB_HOST}:{settings.MARIADB_PORT}/{settings.MARIADB_DB}"
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=AsyncSession)
Base = declarative_base()

# Example model for query history (if using ORM in future)
class QueryHistory(Base):
    __tablename__ = "query_history"
    
    id = Column(Integer, primary_key=True, index=True)
    question = Column(Text, nullable=False)
    generated_sql = Column(Text, nullable=False)
    executed_sql = Column(Text)
    execution_time = Column(Integer)  # milliseconds
    result_count = Column(Integer)
    user_id = Column(String(100))
    timestamp = Column(DateTime, default=DateTime)
    success = Column(Integer, default=1)  # 1 for success, 0 for failure

# Create tables (run this once during setup)
def create_tables():
    Base.metadata.create_all(bind=engine)