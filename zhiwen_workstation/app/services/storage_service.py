from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import List, Optional, Type, TypeVar, Dict, Any
from datetime import datetime
from app.models import Document, Material, TaskRecord, AIConfig
from app.core.config import config
from pathlib import Path
import json
import aiofiles

T = TypeVar("T")


class StorageService:
    def __init__(self, db_session_factory):
        self._db_factory = db_session_factory
        self._storage_dir = Path(config.STORAGE_DIR)
        self._storage_dir.mkdir(parents=True, exist_ok=True)

    def _db(self) -> Session:
        return next(self._db_factory())

    def create_document(self, title: str, content_html: str = "", content_text: str = "",
                        source_url: str = "", tags: str = "") -> Document:
        db = self._db()
        doc = Document(
            title=title,
            content_html=content_html,
            content_text=content_text,
            source_url=source_url,
            tags=tags,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    def get_document(self, doc_id: int) -> Optional[Document]:
        db = self._db()
        return db.query(Document).filter(Document.id == doc_id).first()

    def list_documents(self, page: int = 1, page_size: int = 50, keyword: str = "") -> List[Document]:
        db = self._db()
        query = db.query(Document)
        if keyword:
            like = f"%{keyword}%"
            query = query.filter(
                (Document.title.like(like)) |
                (Document.content_text.like(like))
            )
        return query.order_by(desc(Document.updated_at)).offset((page - 1) * page_size).limit(page_size).all()

    def update_document(self, doc_id: int, **kwargs) -> Optional[Document]:
        db = self._db()
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return None
        for k, v in kwargs.items():
            if hasattr(doc, k):
                setattr(doc, k, v)
        doc.updated_at = datetime.now()
        db.commit()
        db.refresh(doc)
        return doc

    def delete_document(self, doc_id: int) -> bool:
        db = self._db()
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return False
        db.delete(doc)
        db.commit()
        return True

    def create_material(self, title: str, content_html: str = "", content_text: str = "",
                        source_url: str = "", source_domain: str = "", category: str = "未分类",
                        document_id: Optional[int] = None) -> Material:
        db = self._db()
        mat = Material(
            title=title,
            content_html=content_html,
            content_text=content_text,
            source_url=source_url,
            source_domain=source_domain,
            category=category,
            document_id=document_id,
        )
        db.add(mat)
        db.commit()
        db.refresh(mat)
        return mat

    def list_materials(self, page: int = 1, page_size: int = 100, keyword: str = "",
                       category: str = "", document_id: Optional[int] = None) -> List[Material]:
        db = self._db()
        query = db.query(Material)
        if keyword:
            like = f"%{keyword}%"
            query = query.filter(
                (Material.title.like(like)) |
                (Material.content_text.like(like))
            )
        if category:
            query = query.filter(Material.category == category)
        if document_id is not None:
            query = query.filter(Material.document_id == document_id)
        return query.order_by(desc(Material.created_at)).offset((page - 1) * page_size).limit(page_size).all()

    def delete_material(self, mat_id: int) -> bool:
        db = self._db()
        mat = db.query(Material).filter(Material.id == mat_id).first()
        if not mat:
            return False
        db.delete(mat)
        db.commit()
        return True

    def save_task_record(self, task_id: str, name: str, status: str, progress: float = 0.0,
                         message: str = "", result: str = "", error: str = ""):
        db = self._db()
        record = db.query(TaskRecord).filter(TaskRecord.task_id == task_id).first()
        if record:
            record.status = status
            record.progress = progress
            record.message = message
            record.result = result
            record.error = error
            record.updated_at = datetime.now()
        else:
            record = TaskRecord(
                task_id=task_id,
                name=name,
                status=status,
                progress=progress,
                message=message,
                result=result,
                error=error,
            )
            db.add(record)
        db.commit()

    def save_ai_config(self, model_key: str, model_name: str, base_url: str = "",
                       api_key: str = "", model: str = "", is_active: bool = False):
        db = self._db()
        cfg = db.query(AIConfig).filter(AIConfig.model_key == model_key).first()
        if cfg:
            cfg.model_name = model_name
            cfg.base_url = base_url
            cfg.api_key = api_key
            cfg.model = model
            cfg.is_active = is_active
            cfg.updated_at = datetime.now()
        else:
            cfg = AIConfig(
                model_key=model_key,
                model_name=model_name,
                base_url=base_url,
                api_key=api_key,
                model=model,
                is_active=is_active,
            )
            db.add(cfg)
        db.commit()
        return cfg

    def list_ai_configs(self) -> List[AIConfig]:
        db = self._db()
        return db.query(AIConfig).all()

    def get_active_ai_config(self) -> Optional[AIConfig]:
        db = self._db()
        cfg = db.query(AIConfig).filter(AIConfig.is_active == True).first()
        if cfg:
            return cfg
        cfgs = db.query(AIConfig).all()
        return cfgs[0] if cfgs else None

    async def save_file(self, filename: str, content: bytes) -> str:
        path = self._storage_dir / filename
        async with aiofiles.open(path, "wb") as f:
            await f.write(content)
        return str(path)

    def get_file_path(self, filename: str) -> str:
        return str(self._storage_dir / filename)


_storage_service: Optional[StorageService] = None


def get_storage_service() -> StorageService:
    global _storage_service
    if _storage_service is None:
        from app.core.database import get_db
        _storage_service = StorageService(get_db)
    return _storage_service
