from typing import Literal

from fastapi import APIRouter, Depends
from psycopg import Connection

from app.db import get_db
from app.deps import require_roles
from app.models import DecisionIn
from app.services import reviews as svc

router = APIRouter(prefix='/reviews', tags=['reviews'])

REVIEWERS = ('FINANCE', 'LEGAL', 'APPROVER')


@router.get('/my', summary='My assigned review tasks (reviewers)')
def my_reviews(status: Literal['PENDING', 'APPROVED', 'RETURNED', 'REJECTED', 'CANCELLED'] | None = 'PENDING',
               user: dict = Depends(require_roles(*REVIEWERS)), conn: Connection = Depends(get_db)):
    return svc.my_queue(conn, user, status)


@router.post('/{task_id}/decision', summary='Approve, return or reject a task (task assignee)')
def decide(task_id: int, body: DecisionIn, user: dict = Depends(require_roles(*REVIEWERS)),
           conn: Connection = Depends(get_db)):
    return svc.decide(conn, user, task_id, body)
