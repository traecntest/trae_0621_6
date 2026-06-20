import asyncio
import uuid
from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime
import threading


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    task_id: str
    name: str
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0
    message: str = ""
    result: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    callback: Optional[Callable] = None
    _coro: Any = None
    _event: Optional[asyncio.Event] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "name": self.name,
            "status": self.status.value,
            "progress": self.progress,
            "message": self.message,
            "result": self.result if isinstance(self.result, (str, int, float, bool, list, dict, type(None))) else str(self.result),
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class TaskQueue:
    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._queue: asyncio.Queue = asyncio.Queue()
        self._lock = threading.Lock()
        self._running = False
        self._listeners: List[Callable] = []

    def add_listener(self, listener: Callable):
        if listener not in self._listeners:
            self._listeners.append(listener)

    def remove_listener(self, listener: Callable):
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify_listeners(self, task: Task):
        for listener in self._listeners:
            try:
                listener(task)
            except Exception:
                pass

    def create_task(self, name: str, coro, callback: Optional[Callable] = None) -> Task:
        task_id = str(uuid.uuid4())
        task = Task(
            task_id=task_id,
            name=name,
            callback=callback,
            _coro=coro,
        )
        with self._lock:
            self._tasks[task_id] = task
        asyncio.create_task(self._queue.put(task_id))
        return task

    def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    def list_tasks(self, limit: int = 50) -> List[Task]:
        return list(self._tasks.values())[-limit:]

    def update_task(self, task_id: str, **kwargs):
        task = self._tasks.get(task_id)
        if task:
            for k, v in kwargs.items():
                setattr(task, k, v)
            task.updated_at = datetime.now()
            self._notify_listeners(task)

    async def start(self):
        self._running = True
        while self._running:
            try:
                task_id = await asyncio.wait_for(self._queue.get(), timeout=0.5)
                task = self._tasks.get(task_id)
                if not task:
                    continue
                try:
                    self.update_task(task_id, status=TaskStatus.RUNNING, message="开始执行")
                    result = await task._coro
                    self.update_task(task_id, status=TaskStatus.COMPLETED, result=result, progress=1.0, message="执行完成")
                    if task.callback:
                        try:
                            if asyncio.iscoroutinefunction(task.callback):
                                await task.callback(result)
                            else:
                                task.callback(result)
                        except Exception as e:
                            self.update_task(task_id, error=f"回调错误: {str(e)}")
                except Exception as e:
                    self.update_task(task_id, status=TaskStatus.FAILED, error=str(e), message="执行失败")
                    import traceback
                    traceback.print_exc()
                finally:
                    self._queue.task_done()
            except asyncio.TimeoutError:
                continue

    def stop(self):
        self._running = False


_task_queue: Optional[TaskQueue] = None


def get_task_queue() -> TaskQueue:
    global _task_queue
    if _task_queue is None:
        _task_queue = TaskQueue()
    return _task_queue
