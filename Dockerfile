FROM apify/actor-python:3.12

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir .

CMD ["python3", "-m", "citeguard_apify.main"]
