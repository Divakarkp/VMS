import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # Database - Support both PostgreSQL and SQLite
    DATABASE_TYPE: str = os.getenv("DATABASE_TYPE", "sqlite")  # "postgresql" or "sqlite"
    
    if DATABASE_TYPE == "postgresql":
        DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/vms_db")
    else:
        # SQLite for easier development
        DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./vms.db")
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-super-secret-key-change-this-in-production")
    
    # File Upload
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "uploads")
    MAX_FILE_SIZE: int = int(os.getenv("MAX_FILE_SIZE", "10485760"))  # 10MB
    
    # Email Settings
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    
    # QR Code Settings
    QR_CODE_SIZE: int = int(os.getenv("QR_CODE_SIZE", "10"))
    QR_CODE_BORDER: int = int(os.getenv("QR_CODE_BORDER", "2"))
    
    # Timezone
    TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")

settings = Settings() 