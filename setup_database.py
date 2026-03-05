#!/usr/bin/env python3
"""
Database Setup Script for VMS
============================

This script helps you set up the database connection for the Visitor Management System.
"""

import os
import sys
from pathlib import Path

def create_env_file():
    """Create .env file with database configuration"""
    env_content = """# Database Configuration
# Choose between "sqlite" (easier) or "postgresql" (production)
DATABASE_TYPE=sqlite

# For SQLite (default - no setup required)
DATABASE_URL=sqlite:///./vms.db

# For PostgreSQL (uncomment and configure if using PostgreSQL)
# DATABASE_TYPE=postgresql
# DATABASE_URL=postgresql://postgres:your_password@localhost:5432/vms_db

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

# Admin Creation Secret (change this!)
ADMIN_CREATION_SECRET=changeme
"""
    
    env_file = Path(".env")
    if env_file.exists():
        print("⚠️  .env file already exists. Skipping creation.")
        return
    
    with open(".env", "w") as f:
        f.write(env_content)
    print("✅ Created .env file with SQLite configuration")

def check_database_connection():
    """Test database connection"""
    try:
        from app.database import engine
        from app.models import Base
        
        # Test connection
        with engine.connect() as conn:
            print("✅ Database connection successful!")
        
        # Create tables
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created successfully!")
        
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False

def setup_postgresql():
    """Guide for PostgreSQL setup"""
    print("\n📋 PostgreSQL Setup Guide:")
    print("1. Download PostgreSQL from: https://www.postgresql.org/download/windows/")
    print("2. Install PostgreSQL (remember the password for 'postgres' user)")
    print("3. Open pgAdmin or command line")
    print("4. Create a new database called 'vms_db'")
    print("5. Update .env file with your PostgreSQL credentials")
    print("6. Run: python setup_database.py --postgresql")

def main():
    print("🗄️  VMS Database Setup")
    print("=" * 40)
    
    # Check command line arguments
    if len(sys.argv) > 1 and sys.argv[1] == "--postgresql":
        print("Setting up PostgreSQL configuration...")
        # Update .env for PostgreSQL
        env_content = """# Database Configuration
DATABASE_TYPE=postgresql
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/vms_db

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

# Admin Creation Secret (change this!)
ADMIN_CREATION_SECRET=changeme
"""
        with open(".env", "w") as f:
            f.write(env_content)
        print("✅ Updated .env for PostgreSQL")
        print("⚠️  Please update DATABASE_URL with your actual PostgreSQL password!")
        return
    
    # Create .env file
    create_env_file()
    
    # Test database connection
    print("\n🔍 Testing database connection...")
    if check_database_connection():
        print("\n🎉 Database setup complete!")
        print("\nNext steps:")
        print("1. Create admin user: http://localhost:8000/create-admin?secret=changeme")
        print("2. Start the application: python start.py")
        print("3. Access the system: http://localhost:8000")
    else:
        print("\n❌ Database setup failed!")
        print("\nOptions:")
        print("1. Use SQLite (recommended for development):")
        print("   - SQLite is already configured and should work")
        print("   - Try running: python -c 'from app.database import engine; print(engine)'")
        print("\n2. Use PostgreSQL (recommended for production):")
        setup_postgresql()

if __name__ == "__main__":
    main()


