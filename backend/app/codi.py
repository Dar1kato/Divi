import os
import requests
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

url = os.environ.get("VITE_CODI_PN_URL") or "https://api.pey.mx/codi/pn"

def generar_notificacion_push(monto: int, numero: str, concepto: str, ):
    payload = json.dumps({
      "amount": monto,
      "phoneNumber": numero,
      "concept": concepto,
      "expiration": 360,
      "numRef": "1234567",
      "banckAccountId": os.environ.get("VITE_BANK_ACCOUNT_ID")
    })
    headers = {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
      'Authorization': 'Bearer <token>'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    print(response.text)