import httpx
import json
import asyncio
from typing import Any, Dict, List, Optional, Callable
from PySide6.QtCore import QObject, Signal, QThread


class APIClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8765"):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(timeout=30.0)

    def close(self):
        self._client.close()

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def health(self) -> Dict[str, Any]:
        r = self._client.get(self._url("/api/health"))
        return r.json()

    def list_documents(self, keyword: str = "", page: int = 1, page_size: int = 50) -> List[Dict]:
        r = self._client.get(self._url("/api/documents"),
                            params={"keyword": keyword, "page": page, "page_size": page_size})
        return r.json()

    def create_document(self, title: str, content_html: str = "", content_text: str = "",
                        source_url: str = "", tags: str = "") -> Dict:
        r = self._client.post(self._url("/api/documents"), json={
            "title": title,
            "content_html": content_html,
            "content_text": content_text,
            "source_url": source_url,
            "tags": tags,
        })
        return r.json()

    def get_document(self, doc_id: int) -> Dict:
        r = self._client.get(self._url(f"/api/documents/{doc_id}"))
        return r.json()

    def update_document(self, doc_id: int, **kwargs) -> Dict:
        r = self._client.put(self._url(f"/api/documents/{doc_id}"), json=kwargs)
        return r.json()

    def delete_document(self, doc_id: int) -> Dict:
        r = self._client.delete(self._url(f"/api/documents/{doc_id}"))
        return r.json()

    def list_materials(self, keyword: str = "", category: str = "", page: int = 1, page_size: int = 100) -> List[Dict]:
        r = self._client.get(self._url("/api/materials"),
                            params={"keyword": keyword, "category": category, "page": page, "page_size": page_size})
        return r.json()

    def clean_html(self, content_html: str, source_url: str = "") -> Dict:
        r = self._client.post(self._url("/api/process/clean"), json={
            "content_html": content_html,
            "source_url": source_url,
        })
        return r.json()

    def ai_polish(self, content: str, style: str = "official", action: str = "polish") -> Dict:
        r = self._client.post(self._url("/api/process/ai-polish"), json={
            "content": content,
            "style": style,
            "action": action,
        })
        return r.json()

    def format_check(self, content_html: str) -> Dict:
        r = self._client.post(self._url("/api/process/format-check"), json={
            "content_html": content_html,
        })
        return r.json()

    def import_docx(self, filepath: str) -> Dict:
        with open(filepath, "rb") as f:
            r = self._client.post(
                self._url("/api/documents/import-docx"),
                files={"file": (filepath, f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            )
        return r.json()

    def merge_documents(self, files: List[Dict], generate_toc: bool = True, unified_style: bool = True) -> Dict:
        r = self._client.post(self._url("/api/documents/merge"), json={
            "files": files,
            "generate_toc": generate_toc,
            "unified_style": unified_style,
        })
        return r.json()

    def export_docx(self, doc_id: int, save_path: str):
        r = self._client.get(self._url(f"/api/documents/{doc_id}/export-docx"))
        with open(save_path, "wb") as f:
            f.write(r.content)
        return save_path

    def get_task(self, task_id: str) -> Dict:
        r = self._client.get(self._url(f"/api/tasks/{task_id}"))
        return r.json()

    def list_tasks(self, limit: int = 50) -> List[Dict]:
        r = self._client.get(self._url("/api/tasks"), params={"limit": limit})
        return r.json()

    def list_ai_models(self) -> List[Dict]:
        r = self._client.get(self._url("/api/config/ai-models"))
        return r.json()

    def activate_ai_model(self, model_key: str, **kwargs) -> Dict:
        r = self._client.post(self._url(f"/api/config/ai-models/{model_key}/activate"), json=kwargs)
        return r.json()

    def get_standard_config(self) -> Dict:
        r = self._client.get(self._url("/api/config/standard"))
        return r.json()


class BackgroundWorker(QThread):
    finished_sig = Signal(object)
    error_sig = Signal(str)
    progress_sig = Signal(int)

    def __init__(self, func, *args, **kwargs):
        super().__init__()
        self.func = func
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.func(*self.args, **self.kwargs)
            self.finished_sig.emit(result)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error_sig.emit(str(e))
