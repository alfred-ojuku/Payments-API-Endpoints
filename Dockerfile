FROM python:3.10-slim-buster

WORKDIR /mpesa_api

ENV CONSUMER_KEY=Al6KhD66xTdGsHU3eaVPxSZgKAA2GQndbH5jhhmzZH4yVDJQ
ENV CONSUMER_SECRET=9GlCstzfoLbMMjjkKylbDX4jCAE8GfUyRTrULJTTaSZx46OMByWXCOhZIfgqi91v
ENV ONLINE_PASSKEY=3ab553fbef667473bba1549235c20683a660d22686f2c4eb22e3817a411628c1
ENV BUSINESS_SHORTCODE=6746256
ENV STK_URL=https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest
ENV AUTH_URL=https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials
ENV API_KEY=40746fae-f8f9-4d94-a153-bc1343b10ec1


COPY requirements.txt requirements.txt
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .

CMD ["gunicorn", "main:app", "-k", "uvicorn.workers.UvicornWorker", "-w", "1", "-b", "0.0.0.0:8080"]