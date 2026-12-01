from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from .common import DEVICES, find_device

class DeviceResponse(BaseModel):
    id: int
    serial: str
    name: str

app = FastAPI(title="Навчальний API моніторингу")

@app.get("/devices", response_model=list[DeviceResponse])
def devices():
    return list(DEVICES)

@app.get("/devices/{device_id}", response_model=DeviceResponse)
def detail(device_id: int):
    device = find_device(device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return device
