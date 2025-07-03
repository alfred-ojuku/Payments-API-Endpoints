from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.mpesa_route import mpesa_router

origins = ["*"]

app = FastAPI(title="M-Pesa API", version="2.0.0")

app.add_middleware(CORSMiddleware, 
                   allow_origins=origins, 
                  #  allow_credentials=True, 
                   allow_methods=["*"], 
                   allow_headers=["*"], 
                   expose_headers=["*"]
                   )

app.include_router(mpesa_router)