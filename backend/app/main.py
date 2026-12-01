import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

ORIGENES = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

app = FastAPI(title="DiVi API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES,
    allow_methods=["*"],
    allow_headers=["*"],
)


