from extensions import db
from models.task import Task

class TaskService:
    @staticmethod
    def create_task(task_data):
        task = Task(**task_data)
        db.session.add(task)
        db.session.commit()
        return task

    @staticmethod
    def get_task_by_id(task_id: int):
        return Task.query.get(task_id)

    @staticmethod
    def get_all_tasks():
        return Task.query.all()

    @staticmethod
    def update_task(task_id: int, task_data):
        task = TaskService.get_task_by_id(task_id)
        if task:
            for key, value in task_data.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            db.session.commit()
            return task
        return None

    @staticmethod
    def delete_task(task_id: int):
        task = TaskService.get_task_by_id(task_id)
        if task:
            db.session.delete(task)
            db.session.commit()
            return True
        return False
