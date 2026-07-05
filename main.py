from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import date
import re

app = FastAPI()

# ==========================
# Fake Database
# ==========================

assets = [
    {
        "id": 1,
        "serial_number": "SN-MAC-01",
        "model": "MacBook Pro M3",
        "stock_available": 5,
        "status": "READY"
    },
    {
        "id": 2,
        "serial_number": "SN-DELL-02",
        "model": "Dell UltraSharp 27",
        "stock_available": 10,
        "status": "READY"
    },
    {
        "id": 3,
        "serial_number": "SN-THINK-03",
        "model": "ThinkPad X1 Carbon",
        "stock_available": 0,
        "status": "REPAIRING"
    }
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]

# ==========================
# Pydantic
# ==========================

VALID_STATUS = {
    "READY",
    "ALLOCATED",
    "REPAIRING",
    "SCRAPPED"
}


class AssetCreate(BaseModel):
    serial_number: str
    model: str = Field(min_length=2, max_length=255)
    stock_available: int = Field(ge=0)
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        if value not in VALID_STATUS:
            raise ValueError("Invalid status")
        return value


class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(gt=0)
    start_date: date
    duration_months: int = Field(ge=1, le=12)

    @field_validator("employee_email")
    @classmethod
    def validate_email(cls, value):
        pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"

        if not re.match(pattern, value):
            raise ValueError("Invalid email format")

        return value


# ==========================
# Helper
# ==========================

def find_asset(asset_id: int):
    for asset in assets:
        if asset["id"] == asset_id:
            return asset
    return None


# ==========================
# Asset APIs
# ==========================

@app.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(asset: AssetCreate):

    for item in assets:
        if item["serial_number"] == asset.serial_number:
            raise HTTPException(
                status_code=400,
                detail="Serial number already exists"
            )

    new_asset = asset.model_dump()
    new_asset["id"] = len(assets) + 1

    assets.append(new_asset)

    return new_asset


@app.get("/assets")
def get_assets(
    keyword: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    min_stock: Optional[int] = Query(None)
):
    result = assets

    if keyword:
        keyword = keyword.lower()

        result = [
            a for a in result
            if keyword in a["serial_number"].lower()
            or keyword in a["model"].lower()
        ]

    if status_filter:
        result = [
            a for a in result
            if a["status"] == status_filter
        ]

    if min_stock is not None:
        result = [
            a for a in result
            if a["stock_available"] >= min_stock
        ]

    return result


@app.get("/assets/{asset_id}")
def get_asset(asset_id: int):

    asset = find_asset(asset_id)

    if not asset:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    return asset


@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, asset: AssetCreate):

    old = find_asset(asset_id)

    if not old:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    for item in assets:
        if (
            item["serial_number"] == asset.serial_number
            and item["id"] != asset_id
        ):
            raise HTTPException(
                status_code=400,
                detail="Serial number already exists"
            )

    old.update(asset.model_dump())

    return old


@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):

    asset = find_asset(asset_id)

    if not asset:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    assets.remove(asset)

    return {
        "message": "Deleted successfully"
    }


# ==========================
# Allocation APIs
# ==========================

@app.post("/allocations", status_code=status.HTTP_201_CREATED)
def create_allocation(data: AllocationCreate):

    asset = find_asset(data.asset_id)

    if not asset:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    if asset["status"] != "READY":
        raise HTTPException(
            status_code=400,
            detail="Asset is not READY"
        )

    if data.allocated_quantity > asset["stock_available"]:
        raise HTTPException(
            status_code=400,
            detail="Not enough stock"
        )

    asset["stock_available"] -= data.allocated_quantity

    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"

    new_data = data.model_dump()

    new_data["id"] = len(allocations) + 1

    allocations.append(new_data)

    return new_data


@app.get("/allocations")
def get_allocations():
    return allocations