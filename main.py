from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.mpesa_route import mpesa_router
from routes.kcb_route import kcb_router

origins = ["*"]

app = FastAPI(title="Payments API", version="2.0.0")

app.add_middleware(CORSMiddleware, 
                   allow_origins=origins, 
                  #  allow_credentials=True, 
                   allow_methods=["*"], 
                   allow_headers=["*"], 
                   expose_headers=["*"]
                   )

app.include_router(mpesa_router)
app.include_router(kcb_router)