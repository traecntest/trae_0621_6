from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Float
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False, default="未命名文档")
    content_html = Column(Text, default="")
    content_text = Column(Text, default="")
    status = Column(String(50), default="draft")
    source_url = Column(String(1000), default="")
    tags = Column(String(1000), default="")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    materials = relationship("Material", back_populates="document", cascade="all, delete-orphan")


class Material(Base):
    __tablename__ = "materials"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    title = Column(String(500), default="未命名素材")
    content_html = Column(Text, default="")
    content_text = Column(Text, default="")
    source_url = Column(String(1000), default="")
    source_domain = Column(String(255), default="")
    category = Column(String(100), default="未分类")
    created_at = Column(DateTime, default=datetime.now)

    document = relationship("Document", back_populates="materials")


class TaskRecord(Base):
    __tablename__ = "task_records"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(100), unique=True, index=True)
    name = Column(String(500))
    status = Column(String(50), default="pending")
    progress = Column(Float, default=0.0)
    message = Column(Text, default="")
    result = Column(Text, default="")
    error = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class AIConfig(Base):
    __tablename__ = "ai_configs"

    id = Column(Integer, primary_key=True, index=True)
    model_key = Column(String(100), unique=True, index=True)
    model_name = Column(String(255))
    base_url = Column(String(1000), default="")
    api_key = Column(String(1000), default="")
    model = Column(String(255), default="")
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
