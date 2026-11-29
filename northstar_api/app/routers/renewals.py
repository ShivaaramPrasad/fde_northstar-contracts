from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from psycopg import Connection

from app.db import get_db
from app.deps import get_current_user, require_roles
from app.models import RenewalCreate, RenewalUpdate, SubmitIn
from app.services import renewals as svc

router = APIRouter(prefix='/renewals', tags=['renewals'])

Status = Literal['DRAFT', 'IN_REVIEW', 'PENDING_DECISION', 'RETURNED', 'APPROVED', 'REJECTED']


@router.get('', summary='Renewal history list')
def list_renewals(status: Status | None = None, contract_id: int | None = Query(None, gt=0),
                  user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    return svc.list_renewals(conn, user, status, contract_id)


@router.post('', status_code=201, summary='Create a draft renewal request (Procurement)')
def create_renewal(body: RenewalCreate, user: dict = Depends(require_roles('PROCUREMENT')),
                   conn: Connection = Depends(get_db)):
    return svc.create_draft(conn, user, body)


@router.get('/{renewal_id}', summary='Request, current revision and tasks')
def get_renewal(renewal_id: int, user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    return svc.get_renewal(conn, user, renewal_id)


@router.put('/{renewal_id}', summary='Replace draft / returned proposal (creator)')
def update_renewal(renewal_id: int, body: RenewalUpdate, user: dict = Depends(get_current_user),
                   conn: Connection = Depends(get_db)):
    return svc.update_draft(conn, user, renewal_id, body)


@router.delete('/{renewal_id}', status_code=204, response_class=Response,
               summary='Discard an unsubmitted draft (creator)')
def discard_renewal(renewal_id: int, user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    svc.discard_draft(conn, user, renewal_id)
    return Response(status_code=204)


@router.post('/{renewal_id}/submit', summary='Freeze revision, create review tasks (creator)')
def submit_renewal(renewal_id: int, body: SubmitIn, user: dict = Depends(get_current_user),
                   conn: Connection = Depends(get_db)):
    return svc.submit(conn, user, renewal_id, body.expected_row_version)


@router.get('/{renewal_id}/history', summary='Audit timeline for the request')
def renewal_history(renewal_id: int, user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    return svc.history(conn, user, renewal_id)
