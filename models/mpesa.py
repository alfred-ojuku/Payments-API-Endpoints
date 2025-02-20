from pydantic import BaseModel, Field, field_validator

# STK push request body
class STKPushRequest(BaseModel):
    phone: str = Field(..., pattern=r"^254\d{9}$", description="Phone number must start with 254 and be 12 digits long")
    amount: int
    till_number: int = Field(..., ge=1000000, le=9999999, description="Till number must be exactly 7 digits")

    class Config:
        json_schema_extra = {
            "example" : {
                "phone" : "254713849206",
                "amount": 1,
                "till_number": 4169382
            }
        }