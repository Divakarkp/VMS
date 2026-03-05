from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
import traceback
import logging

templates = Jinja2Templates(directory="templates")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('vms.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class VMSException(Exception):
    """Base exception for VMS application"""
    def __init__(self, message: str, error_code: str = None, status_code: int = 400):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        super().__init__(self.message)

class ValidationError(VMSException):
    """Raised when input validation fails"""
    def __init__(self, message: str, field: str = None):
        super().__init__(message, "VALIDATION_ERROR", 400)
        self.field = field

class AuthenticationError(VMSException):
    """Raised when authentication fails"""
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, "AUTHENTICATION_ERROR", 401)

class AuthorizationError(VMSException):
    """Raised when user doesn't have required permissions"""
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, "AUTHORIZATION_ERROR", 403)

class NotFoundError(VMSException):
    """Raised when a resource is not found"""
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, "NOT_FOUND", 404)

class DatabaseError(VMSException):
    """Raised when database operations fail"""
    def __init__(self, message: str = "Database operation failed"):
        super().__init__(message, "DATABASE_ERROR", 500)

def handle_vms_exception(request: Request, exc: VMSException):
    """Handle VMS-specific exceptions"""
    logger.error(f"VMS Exception: {exc.message} (Code: {exc.error_code})")
    
    # If it's an API request, return JSON
    if request.url.path.startswith('/api/'):
        return {
            "success": False,
            "error": exc.message,
            "code": exc.error_code,
            "status_code": exc.status_code
        }
    
    # For web requests, redirect to error page or login
    if isinstance(exc, (AuthenticationError, AuthorizationError)):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    # For other errors, show error page
    return templates.TemplateResponse("error.html", {
        "request": request,
        "error": exc.message,
        "error_code": exc.error_code,
        "status_code": exc.status_code
    })

def handle_generic_exception(request: Request, exc: Exception):
    """Handle generic exceptions"""
    logger.error(f"Unhandled Exception: {str(exc)}")
    logger.error(f"Traceback: {traceback.format_exc()}")
    
    # If it's an API request, return JSON
    if request.url.path.startswith('/api/'):
        return {
            "success": False,
            "error": "An unexpected error occurred",
            "code": "INTERNAL_ERROR",
            "status_code": 500
        }
    
    # For web requests, show generic error page
    return templates.TemplateResponse("error.html", {
        "request": request,
        "error": "An unexpected error occurred. Please try again later.",
        "error_code": "INTERNAL_ERROR",
        "status_code": 500
    })

def validate_required_fields(data: dict, required_fields: list) -> None:
    """Validate that required fields are present"""
    missing_fields = []
    for field in required_fields:
        if field not in data or not data[field]:
            missing_fields.append(field)
    
    if missing_fields:
        raise ValidationError(f"Missing required fields: {', '.join(missing_fields)}")

def validate_file_upload(file, allowed_types: list = None, max_size: int = 10 * 1024 * 1024):
    """Validate file upload"""
    if not file:
        raise ValidationError("No file provided")
    
    if file.size > max_size:
        raise ValidationError(f"File size exceeds maximum allowed size of {max_size // (1024*1024)}MB")
    
    if allowed_types:
        file_extension = file.filename.split('.')[-1].lower()
        if file_extension not in allowed_types:
            raise ValidationError(f"File type not allowed. Allowed types: {', '.join(allowed_types)}")

def log_activity(user_id: int, action: str, details: dict = None):
    """Log user activity for audit purposes"""
    logger.info(f"User {user_id} performed action: {action}")
    if details:
        logger.info(f"Details: {details}")

def sanitize_input(text: str) -> str:
    """Basic input sanitization"""
    if not text:
        return ""
    
    # Remove potentially dangerous characters
    dangerous_chars = ['<', '>', '"', "'", '&']
    for char in dangerous_chars:
        text = text.replace(char, '')
    
    return text.strip()

def validate_email(email: str) -> bool:
    """Basic email validation"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone: str) -> bool:
    """Basic phone number validation"""
    import re
    # Remove all non-digit characters
    digits_only = re.sub(r'\D', '', phone)
    # Check if it's between 10 and 15 digits
    return 10 <= len(digits_only) <= 15 