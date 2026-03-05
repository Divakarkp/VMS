import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import settings
from datetime import datetime

def send_email(to_email: str, subject: str, body: str, html_body: str = None):
    """
    Send email notification
    """
    if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        print(f"[EMAIL] Would send to {to_email}: {subject}")
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = settings.SMTP_USERNAME
        msg['To'] = to_email
        
        # Add text and HTML parts
        text_part = MIMEText(body, 'plain')
        msg.attach(text_part)
        
        if html_body:
            html_part = MIMEText(html_body, 'html')
            msg.attach(html_part)
        
        # Send email
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        
        print(f"[EMAIL] Sent to {to_email}: {subject}")
        return True
        
    except Exception as e:
        print(f"[EMAIL] Error sending to {to_email}: {e}")
        return False

def send_visitor_notification(host_email: str, visitor_name: str, purpose: str):
    """
    Send notification to host about visitor check-in
    """
    subject = f"Visitor Check-in: {visitor_name}"
    body = f"""
    Hello,
    
    A visitor has checked in to see you:
    
    Name: {visitor_name}
    Purpose: {purpose}
    Time: {datetime.now().strftime('%Y-%m-%d %H:%M')}
    
    Please meet them at the reception.
    
    Best regards,
    VMS System
    """
    
    html_body = f"""
    <html>
    <body>
        <h2>Visitor Check-in Notification</h2>
        <p>A visitor has checked in to see you:</p>
        <ul>
            <li><strong>Name:</strong> {visitor_name}</li>
            <li><strong>Purpose:</strong> {purpose}</li>
            <li><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M')}</li>
        </ul>
        <p>Please meet them at the reception.</p>
        <p>Best regards,<br>VMS System</p>
    </body>
    </html>
    """
    
    return send_email(host_email, subject, body, html_body)

def send_leave_approval_notification(user_email: str, status: str, remarks: str = None):
    """
    Send notification about leave request approval/rejection
    """
    subject = f"Leave Request {status.title()}"
    body = f"""
    Hello,
    
    Your leave request has been {status}.
    {f'Remarks: {remarks}' if remarks else ''}
    
    Best regards,
    VMS System
    """
    
    html_body = f"""
    <html>
    <body>
        <h2>Leave Request {status.title()}</h2>
        <p>Your leave request has been <strong>{status}</strong>.</p>
        {f'<p><strong>Remarks:</strong> {remarks}</p>' if remarks else ''}
        <p>Best regards,<br>VMS System</p>
    </body>
    </html>
    """
    
    return send_email(user_email, subject, body, html_body) 