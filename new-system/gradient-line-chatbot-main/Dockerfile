FROM python:3.11.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y libpq-dev gcc
RUN pip install --upgrade pip

COPY ./requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
