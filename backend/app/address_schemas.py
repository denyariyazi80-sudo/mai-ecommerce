from pydantic import BaseModel, ConfigDict, Field


class BuyerAddressCreate(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=8, max_length=30)
    label: str = Field(default="Rumah", min_length=2, max_length=40)
    province: str = Field(min_length=2, max_length=100)
    city: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=5, max_length=10)
    address_line: str = Field(min_length=8, max_length=500)
    notes: str = Field(default="", max_length=300)
    is_default: bool = False


class BuyerAddressUpdate(BuyerAddressCreate):
    pass


class BuyerAddressResponse(BuyerAddressCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
