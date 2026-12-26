from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from app.cache.redis import RedisCacheBackend
from app.core.config import get_settings
from app.repositories.category import CategoryRepository
from app.schemas.category import CategorySchema, CategoryCreateSchema, CategoryUpdateSchema


settings = get_settings()
category_list_schema = TypeAdapter(list[CategorySchema])


class CategoryNotFound(Exception):
    """Категория не найдена в БД"""


class CategoryService:
    def __init__(self, db: Session, cache_redis_url: str):
        self.db = db
        self.category_repository = CategoryRepository(db)
        self.cache = RedisCacheBackend(cache_redis_url, settings.cache_ttl_seconds)

    def list_categories(self) -> list[CategorySchema]:
        return self.cache.get_or_load(
            settings.cache_categories_key, category_list_schema, self._load_categories
        )

    def _load_categories(self) -> list[CategorySchema]:
        categories_orm = self.category_repository.get_all()
        return [CategorySchema.model_validate(category) for category in categories_orm]


    def create_category(self, category_create: CategoryCreateSchema) -> CategorySchema:
        category_orm = self.category_repository.create(name=category_create.name)
        self.db.commit()
        self.cache.invalidate(settings.cache_categories_key)
        return CategorySchema.model_validate(category_orm)

    def update_category(self, category_id: str, category_update: CategoryUpdateSchema) -> CategorySchema:
        category_for_update = self.category_repository.get_by_id(category_id=category_id)
        if not category_for_update:
            raise CategoryNotFound(f"Категория с id {category_id} не найдена")
        if category_update.name is not None:
            category_for_update.name = category_update.name
        self.db.commit()
        self.cache.invalidate(settings.cache_categories_key)
        return CategorySchema.model_validate(category_for_update)


    def delete_category(self, category_id: str) -> None:
        category_for_delete = self.category_repository.get_by_id(category_id=category_id)
        if not category_for_delete:
            raise CategoryNotFound(f"Категория с id {category_id} не найдена")
        self.category_repository.delete(category_for_delete)
        self.db.commit()
        self.cache.invalidate(settings.cache_categories_key)
