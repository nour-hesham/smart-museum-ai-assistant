"""Museum item and item-linked map-node endpoints."""

from fastapi import APIRouter, HTTPException

from repositories import items_repository

router = APIRouter(prefix="/api/items", tags=["Items"])


@router.get("")
def get_all_items():
    """Return museum items used by later search and entity resolution."""

    return {"items": items_repository.list_items()}


@router.get("/{item_id}")
def get_item_by_id(item_id: str):
    """Return full QR and document data for one artifact or hall."""

    item = items_repository.get_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Item not found: {item_id}")
    return item


@router.get("/{item_id}/map-node")
def get_item_map_node(item_id: str):
    """Return the public map node linked to one museum item."""

    row = items_repository.get_item_map_node(item_id)
    if not row:
        raise HTTPException(
            status_code=404,
            detail=f"Map node not found for item: {item_id}",
        )
    if row["node_key"] is None:
        raise HTTPException(
            status_code=404,
            detail=f"Item exists but has no map node: {item_id}",
        )
    return row
