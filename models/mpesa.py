from pydantic import BaseModel

# stk push request body
class STKPushRequest(BaseModel):
    phone: int
    amount: int
    till_number: int

    class Config:
        json_schema_extra = {
            "example" : {
                "phone" : 254713849206,
                "amount": 1,
                "till_number": 4169382
            }
        }