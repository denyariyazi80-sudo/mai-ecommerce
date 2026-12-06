from pydantic import BaseModel, Field


class CodRemittanceCreate(BaseModel):
    courier_reference: str = Field(min_length=4, max_length=120)


class CodRemittanceReview(BaseModel):
    action: str = Field(pattern=r"^(verify|reject)$")
    note: str = Field(default="", max_length=500)
