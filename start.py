#!/usr/bin/env python3
"""
VMS Startup Script
==================

This script provides an easy way to start the Visitor Management System.
It includes basic checks and helpful error messages.
"""

import os
import sys
import subprocess
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 8):
        print("❌ Error: Python 3.8 or higher is required")
        print(f"Current version: {sys.version}")
        return False
    print(f"✅ Python version: {sys.version.split()[0]}")
    return True

def check_dependencies():
    """Check if required dependencies are installed"""
    try:
        import fastapi
        import sqlalchemy
        import alembic
        import passlib
        import qrcode
        import pytz
        print("✅ All dependencies are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("Run: pip install -r requirements.txt")
        return False

def check_env_file():
    """Check if .env file exists"""
    env_file = Path(".env")
    if not env_file.exists():
        print("⚠️  Warning: .env file not found")
        print("Creating basic .env file...")
        
        env_content = """# Database Configuration
DATABASE_URL=postgresql://postgres:password@localhost:5432/vms_db

# Security
SECRET_KEY=your-super-secret-key-change-this-in-production

# File Upload Settings
UPLOAD_DIR=uploads
MAX_FILE_SIZE=10485760

# Email Settings (Optional)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password

# QR Code Settings
QR_CODE_SIZE=10
QR_CODE_BORDER=2

# Timezone
TIMEZONE=Asia/Kolkata
"""
        
        with open(".env", "w") as f:
            f.write(env_content)
        print("✅ Created .env file")
    else:
        print("✅ .env file found")

def check_uploads_directory():
    """Check if uploads directory exists"""
    uploads_dir = Path("uploads")
    if not uploads_dir.exists():
        print("Creating uploads directory...")
        uploads_dir.mkdir(exist_ok=True)
        print("✅ Created uploads directory")
    else:
        print("✅ Uploads directory exists")

def start_application():
    """Start the FastAPI application"""
    print("\n🚀 Starting VMS Application...")
    print("=" * 50)
    
    try:
        # Start uvicorn server
        subprocess.run([
            sys.executable, "-m", "uvicorn", 
            "app.main:app", 
            "--reload", 
            "--host", "0.0.0.0", 
            "--port", "8000"
        ], check=True)
    except KeyboardInterrupt:
        print("\n👋 Application stopped by user")
    except subprocess.CalledProcessError as e:
        print(f"❌ Error starting application: {e}")
        return False
    except FileNotFoundError:
        print("❌ Error: uvicorn not found")
        print("Run: pip install uvicorn")
        return False
    
    return True

def main():
    """Main startup function"""
    print("Visitor Management System (VMS)")
    print("=" * 40)
    
    # Run checks
    if not check_python_version():
        sys.exit(1)
    
    if not check_dependencies():
        sys.exit(1)
    
    check_env_file()
    check_uploads_directory()
    
    print("\n📋 Setup Complete!")
    print("Next steps:")
    print("1. Configure your database in .env file")
    print("2. Run database migrations: alembic upgrade head")
    print("3. Create admin user: http://localhost:8000/create-admin?secret=your-secret")
    print("4. Access the application: http://localhost:8000")
    
    # Ask user if they want to start the application
    response = input("\nStart the application now? (y/n): ").lower().strip()
    if response in ['y', 'yes']:
        start_application()
    else:
        print("To start manually, run: python -m uvicorn app.main:app --reload")

if __name__ == "__main__":
    main() 