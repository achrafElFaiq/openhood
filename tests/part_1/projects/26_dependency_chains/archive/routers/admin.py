from fastapi import APIRouter

from ..deps import AdminUser, Page
from ..quota import quota

router = APIRouter(tags=["admin"])


@router.post("/quota/reset")
async def reset_quota(admin: AdminUser):
    quota.reset()
    return {"by": admin.name}


@router.get("/quota")
async def show_quota(admin: AdminUser, page: Page):
    names = sorted(quota.used)
    return {name: quota.used[name] for name in names[page.offset : page.offset + page.size]}
