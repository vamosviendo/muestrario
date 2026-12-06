# Comandos de django

migrate:
		./.venv/bin/python src/manage.py migrate

migrations:
		./.venv/bin/python src/manage.py makemigrations

test-server:
		./.venv/bin/python src/manage.py runserver 8006


# Testeo y deploy


test:
		./.venv/bin/pytest tests


deploy:
		bash infra/scripts/deploy.sh


# Comandos de control de versiones
tag-live:
		git tag -f LIVE && export TAG=`date +DEPLOYED-%F/%H%M` && git tag $TAG && git push origin -f --tags
