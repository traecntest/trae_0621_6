from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


class MaterialRequest(BaseModel):
    content_html: str = Field(..., description="HTML内容")
    source_url: Optional[str] = Field("", description="来源URL")
    title: Optional[str] = Field("", description="标题")


class DocumentRequest(BaseModel):
    title: str = Field("未命名文档", description="文档标题")
    content_html: Optional[str] = Field("", description="HTML内容")
    content_text: Optional[str] = Field("", description="纯文本内容")
    source_url: Optional[str] = Field("", description="来源URL")
    tags: Optional[str] = Field("", description="标签")


class DocumentResponse(BaseModel):
    id: int
    title: str
    content_html: str
    content_text: str
    status: str
    source_url: str
    tags: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MaterialResponse(BaseModel):
    id: int
    document_id: Optional[int]
    title: str
    content_html: str
    content_text: str
    source_url: str
    source_domain: str
    category: str
    created_at: datetime

    class Config:
        from_attributes = True


class TaskResponse(BaseModel):
    task_id: str
    name: str
    status: str
    progress: float
    message: str
    result: Any
    error: Optional[str]
    created_at: str
    updated_at: str


class AIPolishRequest(BaseModel):
    content: str = Field(..., description="待润色内容")
    style: str = Field("official", description="风格: official(公文)/formal(正式)/casual(轻松)/academic(学术)")
    action: str = Field("polish", description="操作: polish(润色)/correct(纠错)/expand(扩充)/summarize(摘要)")


class AIPolishResponse(BaseModel):
    original: str
    result: str
    diff: Optional[str] = None


class FormatCheckRequest(BaseModel):
    content_html: str = Field(..., description="HTML内容")


class FormatIssue(BaseModel):
    location: str
    issue: str
    suggestion: str
    severity: str


class FormatCheckResponse(BaseModel):
    issues: List[FormatIssue]
    fixed_html: str


class MergeRequest(BaseModel):
    files: List[dict] = Field(..., description="待合并文件列表: [{name, content}]")
    generate_toc: bool = Field(True, description="是否生成目录")
    unified_style: bool = Field(True, description="是否统一样式")
