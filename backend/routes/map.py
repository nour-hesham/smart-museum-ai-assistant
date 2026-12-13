"""Read-only map node endpoints."""

from fastapi import APIRouter

from repositories import navigation_repository

router = APIRouter(prefix="/api/map", tags=["Map"])


@router.get("/nodes")
def get_map_nodes():
    """Return all nodes used to draw pins and route polylines."""

    return {"nodes": navigation_repository.list_map_nodes()}


@router.get("/qr-nodes")
def get_qr_nodes():
    """Return nodes that may become a current location after QR scanning."""

    return {"nodes": navigation_repository.list_qr_nodes()}


@router.get("/destinations")
def get_destination_nodes():
    """Return all public navigation destinations."""

    return {"destinations": navigation_repository.list_destinations()}
