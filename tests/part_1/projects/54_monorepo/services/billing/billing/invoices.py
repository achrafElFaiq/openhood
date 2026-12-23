from fastapi import APIRouter

router = APIRouter()


@router.get("/invoices")
def list_invoices(year: int = 2026):
    return []
