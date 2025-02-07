FROM python:3.10-slim-buster

WORKDIR /mpesa_api

COPY requirements.txt requirements.txt
RUN pip3 install -r requirements.txt

COPY . .

CMD ["python3", "main.py"]