# services/base_service.py
from sqlmodel import SQLModel, Session, select
from typing import Type, TypeVar, List, Optional
from fastapi import HTTPException, status, Depends
from app.core.database import get_session

ModelType = TypeVar("ModelType", bound=SQLModel)

class BaseService:
    def __init__(self, model: Type[ModelType], session: Session):
        self.model = model
        self.session = session


    def create(self, obj_data: ModelType) -> ModelType:
        self.session.add(obj_data)
        self.session.commit()
        self.session.refresh(obj_data)
        return obj_data

    def create_many(self, objects: List[ModelType]) -> List[ModelType]:
        """
        Bulk insert a list of objects into the database.
        """
        self.session.add_all(objects)
        self.session.commit()
        for obj in objects:
            self.session.refresh(obj)
        return objects

    def get(self, obj_id: int) -> Optional[ModelType]:
        obj = self.session.get(self.model, obj_id)
        if not obj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{self.model.__name__} not found")
        return obj

    def list(self) -> List[ModelType]:
        statement = select(self.model)
        objects = self.session.exec(statement).all()
        return objects

    def update(self, obj_id: int, obj_data: ModelType) -> ModelType:
        db_obj = self.session.get(self.model, obj_id)
        if not db_obj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{self.model.__name__} not found")

        for key, value in obj_data.dict(exclude_unset=True).items():
            setattr(db_obj, key, value)

        self.session.commit()
        self.session.refresh(db_obj)
        return db_obj

    def delete(self, obj_id: int) -> None:
        obj = self.session.get(self.model, obj_id)
        if not obj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{self.model.__name__} not found")
        self.session.delete(obj)
        self.session.commit()
