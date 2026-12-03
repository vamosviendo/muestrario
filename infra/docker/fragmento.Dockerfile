FROM python:3.12-slim-bookworm

RUN apt-get update --yes --quiet && apt-get install --yes --quiet --no-install-recommends \
    build-essential \
    libjpeg62-turbo-dev \
    zlib1g-dev \
    libwebp-dev \
 && rm -rf /var/lib/apt/lists/*

RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=America/Argentina/Buenos_Aires

RUN pip install --upgrade pip
COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

WORKDIR /src
COPY src/ /src

RUN DJANGO_SECRET_KEY=build-only DJANGO_ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput --settings=escritor.settings.production

RUN adduser --uid 1234 vv
USER vv

EXPOSE 8005

CMD ["gunicorn", "--bind", ":8005", "-w", "2", "--timeout", "120", "--max-requests", "500", "--max-requests-jitter", "50", "escritor.wsgi:application"]
