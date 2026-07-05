from fastapi import FastAPI, HTTPException, status, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from typing import Any
from datetime import datetime
from enum import Enum

app = FastAPI()

class EnumCarrier(str, Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"

class EnumShipment(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"

class CarrierCreate(BaseModel):
    code: str
    name: str = Field(min_length=3)
    max_weight_capacity: int = Field(gt=0)
    status: EnumCarrier

    @field_validator("status", mode="before")
    @classmethod
    def upper_input(cls, input):
        if isinstance(str, input):
            return input.upper()
        
        return input

class ShipmentCreate(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(gt=0)
    dispatch_date: str
    shift: EnumShipment

    @field_validator("shift", mode="before")
    @classmethod
    def upper_input(cls, input):
        if isinstance(input, str):
            return input.upper()
        
        return input

carriers = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]

class APIResponse(BaseModel):
    status: str
    message: str
    data: Any | None
    error: str | None
    timestamp: str
    path: str

class JSONAPIResponse(BaseModel):
    status_code: int
    content: APIResponse

def create_response_carrier(status_code, status, message, data = None, error = None, path = ""):
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status,
            "message": message,
            "data": data,
            "error": error,
            "timestamp": datetime.now().isoformat(),
            "path": path
        }
    )

@app.exception_handler(HTTPException)
def http_exception_handler(rq: Request, exc:HTTPException):
    return create_response_carrier(
        status_code=exc.status_code,
        status="fail",
        message=exc.detail,
        error=exc.detail,
        path=rq.url.path
    )

def duplicate_code_carrier(carriers: list, code: str):
    for carrier in carriers:
        if carrier['code'] == code:
            return True
        
    return False


# --------------------------- Carriers ---------------------------
@app.get("/carriers", tags=["carriers"], status_code=status.HTTP_200_OK, response_model=JSONAPIResponse)
def get_carriers(rq: Request, keyword: str | None = None, status_carrier: str | None = None, min_weight: int | None = None):
    filter_carrier = carriers

    if keyword:
        filter_carrier = [carrier for carrier in carriers if keyword.lower() in carrier['code'].lower() or keyword.lower() in carrier['name'].lower()]
    if status_carrier:
        filter_carrier = [carrier for carrier in carriers if status_carrier.lower() in carrier['status'].lower()]
    if min_weight:
        filter_carrier = [carrier for carrier in carriers if carrier['max_weight_capacity'] >= min_weight]

    return create_response_carrier(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Lấy danh sách đối tác vận chuyển thành công",
        data=filter_carrier,
        path=rq.url.path
    )

@app.get("/carriers/{carrier_id}", tags=["carriers"], status_code=status.HTTP_200_OK, response_model=JSONAPIResponse)
def get_carrier(carrier_id: int, rq: Request):
    for carrier in carriers:
        if carrier['id'] == carrier_id:
            return create_response_carrier(
                status_code=status.HTTP_200_OK,
                status="success",
                message=f"Lấy danh sách đối tác vận chuyển {carrier['name']} thành công",
                data=carrier,
                path=rq.url.path
            )
        
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")

@app.post("/carriers", tags=['carrier'], status_code=status.HTTP_201_CREATED, response_model=JSONAPIResponse)
def create_carriers(rq: Request, carrier_request: CarrierCreate):
    check_code = duplicate_code_carrier(carriers, carrier_request.code)

    if check_code:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Code is exist")
    
    new_carrier = {
        'id': len(carriers) + 1,
        'code': carrier_request.code,
        'name': carrier_request.name,
        'max_weight_capacity': carrier_request.max_weight_capacity,
        'status': carrier_request.status
    }

    carriers.append(new_carrier)

    return create_response_carrier(
        status_code=status.HTTP_201_CREATED,
        status="success",
        message="Tạo đối tác vận chuyển thành công",
        data=new_carrier,
        path=rq.url.path
    )

@app.put("/carriers/{carrier_id}", tags=["carriers"], status_code=status.HTTP_200_OK, response_model=JSONAPIResponse)
def update_carrier(carrier_id: int, carrier_request: CarrierCreate, rq: Request):
    carrier_update = None
    for carrier in carriers:
        if carrier['id'] == carrier_id:
            carrier_update = carrier

    if not carrier_update:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="carrier not found")
    
    carrier_update.update(carrier_request)

    return create_response_carrier(
        status_code=status.HTTP_200_OK,
        status="success",
        message="cập nhật thông tin đối tác vận chuyển thành công",
        data=carrier_update,
        path=rq.url.path
    )

@app.delete("/carriers/{carrier_id}", tags=['carriers'], status_code=status.HTTP_204_NO_CONTENT)
def delete_carrier(carrier_id: int):
    is_found = False
    for index, carrier in enumerate(carriers):
        if carrier['id'] == carrier_id:
            is_found = True
            carriers.pop(index)

    if not is_found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="carrier not found")

# --------------------------- Shipment ---------------------------
def check_max_weight(current, max):
    if current > max:
        return False
    
    return True

def check_duplicate_shift(shipments, dispatch_date, shift):
    for ship in shipments:
        if ship['dispatch_date'] == dispatch_date and ship['shift'] == shift:
            return False
        
    return True

@app.get("/shipments", tags=['shipments'], status_code=status.HTTP_200_OK)
def get_shipments(rq: Request):
    return create_response_carrier(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Lấy danh sách lô hàng thành công",
        data=shipments,
        path=rq.url.path
    )

@app.post("/shipments", tags=['shipments'], status_code=status.HTTP_201_CREATED)
def create_shipment(shipment_request: ShipmentCreate, rq: Request):
    id_carrier = [carrier['carrier_id'] for carrier in carriers]

    if shipment_request.carrier_id not in id_carrier:    
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="carrier not found")
        
    max_weight = None
    for carrier in carriers:
        if carrier["carrier_id"] == shipment_request.carrier_id:

            if carrier["status"] != "ACTIVE":
                raise HTTPException(...)

            max_weight = carrier["max_weight_capacity"]
            break

    check_weight = check_max_weight(shipment_request.total_weight, max_weight)

    if not check_weight:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tổng khối lượng đang lớn hơn khối lượng tối đa")
    
    check_shift = check_duplicate_shift(shipments, shipment_request.dispatch_date, shipment_request.shift)

    if not check_shift:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ngày và ca làm việc bị trùng")
            
    new_shipment = {
        "carrier_id": shipment_request.carrier_id,
        "order_reference": shipment_request.order_reference,
        "total_weight": shipment_request.total_weight,
        "dispatch_date": shipment_request.dispatch_date,
        "shift": shipment_request.shift
    }

    shipments.append(new_shipment)

    return create_response_carrier(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Tạo lô hàng thành công",
        data=new_shipment,
        path=rq.url.path
    )