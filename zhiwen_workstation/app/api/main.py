from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from typing import List, Optional
import json
from datetime import datetime
import asyncio

from app.core.config import config
from app.core.database import init_db, get_db
from app.core.task_queue import get_task_queue, TaskStatus, Task
from app.schemas import (
    MaterialRequest, DocumentRequest, DocumentResponse, MaterialResponse,
    TaskResponse, AIPolishRequest, AIPolishResponse,
    FormatCheckRequest, FormatCheckResponse, FormatIssue, MergeRequest
)
from app.services import (
    get_dom_cleaner, get_rules_engine, get_docx_merger, get_storage_service
)

app = FastAPI(
    title=config.APP_NAME,
    version=config.APP_VERSION,
    description="智文公文工作台 - 本地化智能文档处理系统",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    init_db()
    task_queue = get_task_queue()
    asyncio.create_task(task_queue.start())


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.get("/api/documents", response_model=List[DocumentResponse])
async def list_documents(page: int = 1, page_size: int = 50, keyword: str = ""):
    storage = get_storage_service()
    return storage.list_documents(page=page, page_size=page_size, keyword=keyword)


@app.post("/api/documents", response_model=DocumentResponse)
async def create_document(req: DocumentRequest):
    storage = get_storage_service()
    return storage.create_document(
        title=req.title,
        content_html=req.content_html,
        content_text=req.content_text,
        source_url=req.source_url,
        tags=req.tags,
    )


@app.get("/api/documents/{doc_id}", response_model=Optional[DocumentResponse])
async def get_document(doc_id: int):
    storage = get_storage_service()
    doc = storage.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


@app.put("/api/documents/{doc_id}", response_model=DocumentResponse)
async def update_document(doc_id: int, req: DocumentRequest):
    storage = get_storage_service()
    doc = storage.update_document(
        doc_id,
        title=req.title,
        content_html=req.content_html,
        content_text=req.content_text,
        source_url=req.source_url,
        tags=req.tags,
    )
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: int):
    storage = get_storage_service()
    ok = storage.delete_document(doc_id)
    if not ok:
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"ok": True}


@app.get("/api/materials", response_model=List[MaterialResponse])
async def list_materials(page: int = 1, page_size: int = 100, keyword: str = "",
                         category: str = "", document_id: Optional[int] = None):
    storage = get_storage_service()
    return storage.list_materials(page=page, page_size=page_size, keyword=keyword,
                                  category=category, document_id=document_id)


@app.post("/api/materials/collect")
async def collect_material(req: MaterialRequest):
    cleaner = get_dom_cleaner()
    result = cleaner.clean(req.content_html, req.source_url)
    storage = get_storage_service()
    mat = storage.create_material(
        title=req.title or result["title"],
        content_html=result["html"],
        content_text=result["text"],
        source_url=req.source_url,
        source_domain=result["source_domain"],
    )
    return {
        "material_id": mat.id,
        "title": mat.title,
        "content_html": mat.content_html,
        "content_text": mat.content_text,
        "source_domain": mat.source_domain,
    }


@app.post("/api/process/clean")
async def process_clean(req: MaterialRequest):
    cleaner = get_dom_cleaner()
    return cleaner.clean(req.content_html, req.source_url)


@app.post("/api/process/ai-polish")
async def ai_polish(req: AIPolishRequest):
    from app.services.ai_dispatcher import get_ai_dispatcher
    from app.core.config import config

    storage = get_storage_service()
    active_cfg = storage.get_active_ai_config()
    if active_cfg:
        model_key = active_cfg.model_key
        model_cfg = {
            "base_url": active_cfg.base_url,
            "api_key": active_cfg.api_key,
            "model": active_cfg.model,
        }
    else:
        model_key = config.DEFAULT_AI_MODEL
        model_cfg = config.AI_MODELS.get(model_key, {})

    dispatcher = get_ai_dispatcher(model_key, model_cfg)

    async def do_polish():
        try:
            result = await dispatcher.process_text(req.content, style=req.style, action=req.action)
            return {"original": req.content, "result": result}
        except Exception as e:
            raise

    task_queue = get_task_queue()
    task = task_queue.create_task(f"AI润色-{req.style}-{req.action}", do_polish())
    storage.save_task_record(task.task_id, task.name, task.status.value)

    return {"task_id": task.task_id, "name": task.name, "status": task.status.value}


@app.post("/api/process/format-check")
async def format_check(req: FormatCheckRequest):
    engine = get_rules_engine()
    issues, fixed_html = engine.check_and_fix(req.content_html)
    return FormatCheckResponse(
        issues=[FormatIssue(**i.to_dict()) for i in issues],
        fixed_html=fixed_html,
    )


@app.post("/api/documents/import-docx")
async def import_docx(file: UploadFile = File(...)):
    merger = get_docx_merger()
    content = await file.read()
    try:
        result = merger.import_docx(content)
        storage = get_storage_service()
        doc = storage.create_document(
            title=result["title"],
            content_html=result["html"],
            content_text=result["text"],
            source_url=file.filename or "",
        )
        return {
            "document_id": doc.id,
            "title": result["title"],
            "headings": result["headings"],
            "paragraph_count": len(result["paragraphs"]),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"DOCX导入失败: {str(e)}")


@app.post("/api/documents/merge")
async def merge_documents(req: MergeRequest):
    merger = get_docx_merger()
    docs_data = []
    for f in req.files:
        content = f.get("content", "")
        if content.startswith("data:"):
            import base64
            content = base64.b64decode(content.split(",", 1)[1])
        else:
            content = content.encode("utf-8")
        docs_data.append(merger.import_docx(content))

    result = merger.merge_documents(
        docs_data,
        generate_toc=req.generate_toc,
        unified_style=req.unified_style,
    )

    storage = get_storage_service()
    doc = storage.create_document(
        title=result["title"],
        content_html=result["html"],
        content_text=result["text"],
        tags="合并文档",
    )

    return {
        "document_id": doc.id,
        "title": result["title"],
        "toc": result.get("toc", []),
        "heading_count": len(result["headings"]),
    }


@app.get("/api/documents/{doc_id}/export-docx")
async def export_docx(doc_id: int):
    from pathlib import Path
    from app.core.config import TEMP_DIR

    storage = get_storage_service()
    doc = storage.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    filename = f"export_{doc_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
    output_path = str(TEMP_DIR / filename)
    merger = get_docx_merger()
    merger.export_docx(doc.content_html, output_path)
    return FileResponse(path=output_path, filename=filename, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@app.get("/api/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    tq = get_task_queue()
    task = tq.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return TaskResponse(**task.to_dict())


@app.get("/api/tasks", response_model=List[TaskResponse])
async def list_tasks(limit: int = 50):
    tq = get_task_queue()
    return [TaskResponse(**t.to_dict()) for t in tq.list_tasks(limit)]


@app.get("/api/config/standard")
async def get_standard_config():
    engine = get_rules_engine()
    return engine.get_standard_specs()


@app.get("/api/config/ai-models")
async def list_ai_models():
    storage = get_storage_service()
    saved = storage.list_ai_configs()
    result = []
    saved_keys = set(c.model_key for c in saved)
    for cfg in saved:
        result.append({
            "key": cfg.model_key,
            "name": cfg.model_name,
            "base_url": cfg.base_url,
            "api_key": "***" if cfg.api_key else "",
            "model": cfg.model,
            "is_active": cfg.is_active,
        })
    for key, cfg in config.AI_MODELS.items():
        if key not in saved_keys:
            result.append({
                "key": key,
                "name": cfg["name"],
                "base_url": cfg.get("base_url", ""),
                "api_key": "",
                "model": cfg.get("model", ""),
                "is_active": (key == config.DEFAULT_AI_MODEL),
            })
    return result


@app.post("/api/config/ai-models/{model_key}/activate")
async def activate_ai_model(model_key: str, data: dict = {}):
    storage = get_storage_service()
    base_url = data.get("base_url", "")
    api_key = data.get("api_key", "")
    model = data.get("model", "")
    name = data.get("name", model_key)

    for cfg in storage.list_ai_configs():
        storage.save_ai_config(
            model_key=cfg.model_key,
            model_name=cfg.model_name,
            base_url=cfg.base_url,
            api_key=cfg.api_key,
            model=cfg.model,
            is_active=False,
        )

    if not base_url and model_key in config.AI_MODELS:
        base_url = config.AI_MODELS[model_key].get("base_url", "")
        model = model or config.AI_MODELS[model_key].get("model", "")
        name = config.AI_MODELS[model_key].get("name", name)

    cfg = storage.save_ai_config(
        model_key=model_key,
        model_name=name,
        base_url=base_url,
        api_key=api_key,
        model=model,
        is_active=True,
    )
    return {"ok": True, "key": cfg.model_key}


class WSManager:
    def __init__(self):
        self.connections: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.connections:
            self.connections.remove(ws)

    async def broadcast(self, message: dict):
        for ws in list(self.connections):
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(ws)


ws_manager = WSManager()


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            data = await ws.receive_text()
            try:
                msg = json.loads(data)
                msg_type = msg.get("type")

                if msg_type == "ping":
                    await ws.send_json({"type": "pong", "timestamp": datetime.now().isoformat()})

                elif msg_type == "collect":
                    cleaner = get_dom_cleaner()
                    result = cleaner.clean(
                        msg.get("content_html", ""),
                        msg.get("source_url", "")
                    )
                    storage = get_storage_service()
                    mat = storage.create_material(
                        title=msg.get("title") or result["title"],
                        content_html=result["html"],
                        content_text=result["text"],
                        source_url=msg.get("source_url", ""),
                        source_domain=result["source_domain"],
                    )
                    await ws.send_json({
                        "type": "material_saved",
                        "material_id": mat.id,
                        "title": mat.title,
                    })
                    await ws_manager.broadcast({
                        "type": "new_material",
                        "material_id": mat.id,
                        "title": mat.title,
                        "source_domain": mat.source_domain,
                    })

                else:
                    await ws.send_json({"type": "unknown", "echo": msg})

            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "message": "无效JSON"})
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
    except Exception as e:
        ws_manager.disconnect(ws)


def create_app():
    return app
