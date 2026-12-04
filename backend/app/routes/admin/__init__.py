"""Admin API — every route is mounted under /api/admin.

Sub-routers are included in a fixed order; route registration order matters for
path matching (e.g. PATCH /exhibitions/reorder must precede /exhibitions/{id}).
"""

from fastapi import APIRouter

from . import auth, backups, content, exhibitions, photos, system

router = APIRouter(prefix="/api/admin", tags=["admin"])

for _module in (auth, exhibitions, photos, content, backups, system):
    router.include_router(_module.router)
