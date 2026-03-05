# app/models.py
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
import pytz
from app.database import Base  # ✅ import Base from database.py


def utcnow():
    return datetime.now(pytz.utc)


class Visitor(Base):
    __tablename__ = 'visitors'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    mobile = Column(String, nullable=False)
    company = Column(String, nullable=False)
    address = Column(String, nullable=False)
    vehicle_no = Column(String, nullable=False)
    photo = Column(String, nullable=False)  # file path or URL
    id_proof = Column(String, nullable=False)  # file path or URL
    id_number = Column(String, nullable=True)  # New field for ID number
    purpose = Column(String, nullable=False)
    registered_at = Column(DateTime(timezone=True), default=utcnow)
    visits = relationship('VisitLog', back_populates='visitor')


class Employee(Base):
    __tablename__ = 'employees'
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete="CASCADE"), nullable=True)  # Link to user
    manager_id = Column(Integer, ForeignKey('employees.id'), nullable=True)  # New: manager relationship
    is_manager = Column(Integer, default=0)  # 0 = not manager, 1 = manager
    name = Column(String, nullable=False)
    email = Column(String, nullable=False, unique=True)
    department = Column(String, nullable=True)
    phone = Column(String, nullable=True, unique=True)
    visits = relationship('VisitLog', back_populates='employee')
    invitations = relationship('Invitation', back_populates='employee')
    user = relationship('User', backref='employee', lazy='joined')


class VisitLog(Base):
    __tablename__ = 'visit_logs'
    id = Column(Integer, primary_key=True, index=True)
    visitor_id = Column(Integer, ForeignKey('visitors.id'))
    employee_id = Column(Integer, ForeignKey('employees.id', ondelete="CASCADE"))
    purpose = Column(String, nullable=True)
    checkin_time = Column(DateTime(timezone=True), default=utcnow)
    checkout_time = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, nullable=True)
    zone = Column(String, nullable=True)
    visitor = relationship('Visitor', back_populates='visits')
    employee = relationship('Employee', back_populates='visits', passive_deletes=True)


class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False)


class Invitation(Base):
    __tablename__ = 'invitations'
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey('employees.id', ondelete="CASCADE"))
    visitor_name = Column(String, nullable=False)
    purpose = Column(String, nullable=True)
    valid_until = Column(DateTime, nullable=True)
    pre_qr_code = Column(String, nullable=True)
    status = Column(String, nullable=True)
    employee = relationship('Employee', back_populates='invitations', passive_deletes=True)


class InwardOutwardLog(Base):
    __tablename__ = 'inward_outward_logs'
    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    quantity = Column(Integer, nullable=True)
    vendor = Column(String, nullable=True)
    purpose = Column(String, nullable=True)
    document_url = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow)


class LeaveRequest(Base):
    __tablename__ = 'leave_requests'
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete="CASCADE"), nullable=False)
    manager_id = Column(Integer, ForeignKey('employees.id'), nullable=True)  # New: assigned manager
    type = Column(String, nullable=False)  # 'leave', 'early_permission', 'half_day'
    from_date = Column(DateTime(timezone=True), nullable=False)
    to_date = Column(DateTime(timezone=True), nullable=True)
    from_time = Column(String, nullable=True)  # For early permission
    to_time = Column(String, nullable=True)    # For early permission
    half_day_type = Column(String, nullable=True)  # 'first_half' or 'second_half'
    reason = Column(Text, nullable=False)
    manager_status = Column(String, default='pending')  # pending/approved/rejected/skipped
    hr_status = Column(String, default='pending')  # pending/approved/rejected
    manager_remarks = Column(Text, nullable=True)
    hr_remarks = Column(Text, nullable=True)
    manager_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    hr_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, default='pending')  # legacy, for compatibility
    requested_at = Column(DateTime(timezone=True), default=utcnow)
    reviewed_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    remarks = Column(Text, nullable=True)
    user = relationship('User', foreign_keys=[user_id], backref='leave_requests')
    reviewer = relationship('User', foreign_keys=[reviewed_by], backref='reviewed_leave_requests')
