from extensions import db
from models.task_type import TaskType
from typing import List, Optional

class TaskTypeService:
    @staticmethod
    def get_task_types() -> List[TaskType]:
        return TaskType.query.all()

    @staticmethod
    def get_task_type(task_type_id: int) -> Optional[TaskType]:
        return TaskType.query.get(task_type_id)

    @staticmethod
    def create_task_type(task_type_data: dict) -> TaskType:
        task_type = TaskType(**task_type_data)
        db.session.add(task_type)
        db.session.commit()
        return task_type

    @staticmethod
    def update_task_type(task_type_id: int, task_type_data: dict) -> Optional[TaskType]:
        task_type = TaskTypeService.get_task_type(task_type_id)
        if task_type:
            for key, value in task_type_data.items():
                if hasattr(task_type, key):
                    setattr(task_type, key, value)
            db.session.commit()
            return task_type
        return None

    @staticmethod
    def delete_task_type(task_type_id: int) -> bool:
        task_type = TaskTypeService.get_task_type(task_type_id)
        if task_type:
            db.session.delete(task_type)
            db.session.commit()
            return True
        return False
