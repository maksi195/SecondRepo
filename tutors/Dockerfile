FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt /app
RUN pip install --upgrade pip && pip install -r /app/requirements.txt
EXPOSE 8000
COPY ./ /app
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
