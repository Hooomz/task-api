from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from task_api.deps import CurrentUser, DbSession
from task_api.models import Task
from task_api.schemas import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, db: DbSession, current_user: CurrentUser) -> Task:
    task = Task(
        title=payload.title,
        description=payload.description,
        owner_id=current_user.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    db: DbSession,
    current_user: CurrentUser,
    completed: bool | None = Query(default=None),
) -> list[Task]:
    stmt = select(Task).where(Task.owner_id == current_user.id)
    if completed is not None:
        stmt = stmt.where(Task.completed == completed)
    stmt = stmt.order_by(Task.id.desc())
    return list(db.scalars(stmt).all())


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, db: DbSession, current_user: CurrentUser) -> Task:
    task = db.scalar(
        select(Task).where(Task.id == task_id, Task.owner_id == current_user.id)
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> Task:
    task = db.scalar(
        select(Task).where(Task.id == task_id, Task.owner_id == current_user.id)
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(task, field, value)

    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: DbSession, current_user: CurrentUser) -> None:
    task = db.scalar(
        select(Task).where(Task.id == task_id, Task.owner_id == current_user.id)
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    db.delete(task)
    db.commit()