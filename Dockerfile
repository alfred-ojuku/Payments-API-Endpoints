FROM python:3.10-slim-buster

WORKDIR /mpesa_api

COPY requirements.txt requirements.txt
RUN pip3 install -r requirements.txt

ENV CONSUMER_KEY="Al6KhD66xTdGsHU3eaVPxSZgKAA2GQndbH5jhhmzZH4yVDJQ"
ENV CONSUMER_SECRET="9GlCstzfoLbMMjjkKylbDX4jCAE8GfUyRTrULJTTaSZx46OMByWXCOhZIfgqi91v"
ENV ONLINE_PASSKEY="3ab553fbef667473bba1549235c20683a660d22686f2c4eb22e3817a411628c1"
ENV BUSINESS_SHORTCODE="6746256"
ENV STK_URL="https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
ENV AUTH_URL="https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
ENV CONSUMER_KEY_SANDBOX="RbpAytCtscJXrzOrHJFUq7laPZNq6hEAc5GJ70G8sYFgBkGU"
ENV CONSUMER_SECRET_SANDBOX="0jk4PDTYRrBlrBONYWpd9FE7MeAkoPnRqOCIa88fs2IXbu7REz4Uq03uB9AkQmjj"
ENV ONLINE_PASSKEY_SANDBOX="bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919"
ENV BUSINESS_SHORTCODE_SANDBOX="174379"
ENV STK_URL_SANDBOX="https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
ENV AUTH_URL_SANDBOX="https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
ENV API_KEY=40746fae-f8f9-4d94-a153-bc1343b10ec1
ENV DB_USER="developers"
ENV DB_HOST="34.135.148.151"
ENV DB_PASSWORD="roam2024"
ENV DB_NAME="mpesa"

COPY . .

CMD ["python3", "main.py"]