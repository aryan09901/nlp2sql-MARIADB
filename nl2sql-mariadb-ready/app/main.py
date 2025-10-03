import sys
import os
# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.routes import query, history, schema, admin
from app.core.security import get_current_user
from app.config import settings
import uvicorn

app = FastAPI(
    title="MariaQueryAI Pro - Advanced NL to SQL",
    description="Enhanced MariaDB Natural Language to SQL with AI-powered optimizations",
    version="2.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers with dependencies
app.include_router(query.router, prefix="/api", tags=["Query"])
app.include_router(schema.router, prefix="/api", tags=["Schema"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])

# Mount static files for dashboard
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/", include_in_schema=False)
async def read_index():
    """Serves the main dashboard HTML file."""
    return FileResponse('app/static/index.html')

@app.get("/health")
async def health_check():
    return {"status": "healthy", "database": "connected"}

if __name__ == "__main__":
    import socket
    try:
        host_ip = socket.gethostbyname(socket.gethostname())
    except socket.gaierror:
        host_ip = "127.0.0.1" # Fallback if hostname resolution fails
    print("="*80)
    print("🚀 Your MariaQueryAI Pro application is running! 🚀")
    print(f"\n🔗 Access it here:\n   - On this machine: http://127.0.0.1:8000\n   - On your network: http://{host_ip}:8000\n")
    print("👉 Share the 'On your network' link with others on the same Wi-Fi or network.")
    print("="*80)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )