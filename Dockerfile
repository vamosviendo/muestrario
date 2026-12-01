FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=America/Argentina/Buenos_Aires

RUN adduser --disabled-password --uid 1234 muestrario

RUN python -m venv /.venv
ENV PATH="/.venv/bin:$PATH"

RUN pip install --upgrade pip

WORKDIR /src

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

COPY src /src

ENV DJANGO_DB_PATH=/data/db/db.sqlite3 \
    DJANGO_MEDIA_ROOT=/data/media \
    DJANGO_STATIC_ROOT=/src/staticfiles

RUN mkdir -p /data/db /data/media && chown -R muestrario:muestrario /data /src

RUN DJANGO_SECRET_KEY=build-only DJANGO_ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput --settings=muestrario.settings.production \
 && chown -R muestrario:muestrario /src/staticfiles

USER muestrario

EXPOSE 8000

CMD ["gunicorn", "--bind", ":8000", "--workers", "1", "muestrario.wsgi:application"]
