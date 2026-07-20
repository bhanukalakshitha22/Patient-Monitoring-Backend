from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    bed_requests,
    conversations,
    nurse_alerts,
    patients,
    reports,
    rules,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(patients.router)
api_router.include_router(reports.router)
api_router.include_router(conversations.router)
api_router.include_router(bed_requests.router)
api_router.include_router(nurse_alerts.router)
api_router.include_router(rules.router)
