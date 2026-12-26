from pydantic import TypeAdapter
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.repositories.task import TaskRepository
from app.schemas.task import TaskSchema, TaskCreateSchema, TaskUpdateSchema
from app.cache.redis import RedisCacheBackend


settings = get_settings()
task_list_schema = TypeAdapter(list[TaskSchema])

class TaskNotFound(Exception):
    """Задача не найдена в БД"""


class TaskService:
    def __init__(self, db: Session, cache_redis_url: str):
        self.db = db
        self.task_repository = TaskRepository(db)
        self.cache = RedisCacheBackend(cache_redis_url, settings.cache_ttl_seconds)

    def list_tasks(self) -> list[TaskSchema]:
        return self.cache.get_or_load(settings.cache_tasks_key, task_list_schema, self._load_tasks)

    def _load_tasks(self) -> list[TaskSchema]:
        return [TaskSchema.model_validate(task) for task in self.task_repository.get_all()]

    def create_task(self, task_create: TaskCreateSchema) -> TaskSchema:
        task_orm = self.task_repository.create(title=task_create.title)
        self.db.commit()
        self.cache.invalidate(settings.cache_tasks_key)
        self.db.refresh(task_orm)
        return TaskSchema.model_validate(task_orm)


    def update_task(self, task_id: str, task_update: TaskUpdateSchema) -> TaskSchema:
        task_for_update = self.task_repository.get_by_id(task_id=task_id)
        if not task_for_update:
            raise TaskNotFound(f"Задача с id {task_id} не найдена")
        if task_update.title is not None:
            task_for_update.title = task_update.title
        if task_update.completed is not None:
            task_for_update.completed = task_update.completed
        self.db.commit()
        self.cache.invalidate(settings.cache_tasks_key)
        return TaskSchema.model_validate(task_for_update)


    def delete_task(self, task_id: str) -> None:
        task_for_delete = self.task_repository.get_by_id(task_id=task_id)
        if not task_for_delete:
            raise TaskNotFound(f"Задача с id {task_id} не найдена")
        self.task_repository.delete(task_for_delete)
        self.db.commit()
        self.cache.invalidate(settings.cache_tasks_key)
