from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    chatbot,
    claims,
    complaints,
    damage,
    farmers,
    farms,
    fraud,
    insurers,
    notifications,
    policies,
    weather,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(farmers.router)
api_v1_router.include_router(farms.router)
api_v1_router.include_router(policies.router)
api_v1_router.include_router(claims.router)
api_v1_router.include_router(damage.router)
api_v1_router.include_router(fraud.router)
api_v1_router.include_router(complaints.router)
api_v1_router.include_router(insurers.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(chatbot.router)
api_v1_router.include_router(weather.router)
