"""Dashboard, contracts and documents (read-only, scoped through contract_access)."""
from fastapi import APIRouter, Depends, Query, Response
from psycopg import Connection

from app.db import get_db
from app.deps import get_current_user, require_roles
from app.services import contracts as svc

router = APIRouter(tags=['contracts'])


@router.get('/dashboard/summary', summary='Due / awaiting / overdue counts (Procurement)')
def dashboard_summary(window_days: int = Query(30, ge=1, le=365),
                      user: dict = Depends(require_roles('PROCUREMENT')), conn: Connection = Depends(get_db)):
    return svc.dashboard_summary(conn, user, window_days)


@router.get('/contracts', summary='Due and overdue contracts in scope')
def list_contracts(due_within: int | None = Query(None, ge=1, le=365, description='Omit to list every contract in scope'),
                   include_overdue: bool = True, search: str | None = Query(None, max_length=100),
                   page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                   user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    return svc.list_contracts(conn, user, due_within, include_overdue, search, page, size)


@router.get('/contracts/{contract_id}', summary='Detail, approved version, history')
def contract_detail(contract_id: int, user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    return svc.contract_detail(conn, user, contract_id)


@router.get('/documents/{version_id}/content', summary='Stream the contract PDF', tags=['documents'],
            response_class=Response, responses={200: {'content': {'application/pdf': {}}}})
def document_content(version_id: int, user: dict = Depends(get_current_user), conn: Connection = Depends(get_db)):
    data, file_name = svc.document_content(conn, user, version_id)
    return Response(content=data, media_type='application/pdf',
                    headers={'Content-Disposition': f'inline; filename="{file_name}"',
                             'Cache-Control': 'no-store'})
