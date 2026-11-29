"""Northstar Renewal MVP API (design V0). Run: uvicorn app.main:app --reload  (from northstar_api/)."""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.deps import correlation_id, new_correlation_id
from app.errors import register_error_handlers
from app.routers import auth, contracts, renewals, reviews

API_PREFIX = '/api/v1'

app = FastAPI(title='Northstar Renewal MVP API', version='0.1.0',
              description='Contract renewal requests with Finance + Legal review and final approval. '
                          'Sign in with POST /api/v1/auth/login, then click **Authorize** and paste the access_token.')

app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173'], allow_credentials=False,
                   allow_methods=['*'], allow_headers=['*'], expose_headers=['X-Correlation-ID'])


@app.middleware('http')
async def add_correlation_id(request: Request, call_next):
    cid = new_correlation_id()
    token = correlation_id.set(cid)
    try:
        response = await call_next(request)
    finally:
        correlation_id.reset(token)
    response.headers['X-Correlation-ID'] = cid
    return response


register_error_handlers(app)
for r in (auth.router, contracts.router, renewals.router, reviews.router):
    app.include_router(r, prefix=API_PREFIX)


@app.get('/health', tags=['health'])
def health():
    return {'status': 'ok'}
