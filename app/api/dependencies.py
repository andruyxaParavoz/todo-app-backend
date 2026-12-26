from fastapi import Depends
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.db.session import get_db
from app.services.task import TaskService
from app.services.category import CategoryService


def get_task_service(db: Session = Depends(get_db)):
    """Функция для инъекции зависимости TaskService"""
    return TaskService(db, cache_redis_url=get_settings().REDIS_URL)


def get_category_service(db: Session = Depends(get_db)):
    """Функция для инъекции зависимости CategoryService"""
    return CategoryService(db, cache_redis_url=get_settings().REDIS_URL)


