# Comandos de django

migrate:
		./.venv/bin/python src/manage.py migrate

migrations:
		./.venv/bin/python src/manage.py makemigrations

test-server:
		./.venv/bin/python src/manage.py runserver 8006


# Testeo y deploy

PYTEST := ./.venv/bin/pytest

.PHONY: test test-headless test-unit test-functional test-functional-headless smoke-local smoke-public

test: test-unit test-functional

test-headless: test-unit test-functional-headless

test-unit:
	$(PYTEST) tests/unit \
		--ignore=tests/unit/vvdemo/commands/test_command_seed_finper.py \
		--ignore=tests/unit/vvdemo/commands/test_command_seed_fragmento.py
	$(PYTEST) tests/unit/vvdemo/commands/test_command_seed_finper.py \
		--ds=tests.settings_finper
	$(PYTEST) tests/unit/vvdemo/commands/test_command_seed_fragmento.py \
		--ds=tests.settings_fragmento

test-functional:
	DEMO_FUNCTIONAL=1 $(PYTEST) tests/functional

test-functional-headless:
	DEMO_FUNCTIONAL=1 SELENIUM_HEADLESS=1 $(PYTEST) tests/functional

smoke-local:
	bash infra/scripts/smoke.sh local

smoke-public:
	bash infra/scripts/smoke.sh public

deploy:
		bash infra/scripts/deploy.sh


# Comandos de control de versiones
tag-live:
		git tag -f LIVE && export TAG=`date +DEPLOYED-%F/%H%M` && git tag $TAG && git push origin -f --tags
