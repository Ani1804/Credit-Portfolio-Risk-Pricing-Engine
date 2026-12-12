PY := .venv/bin/python
RUN := PYTHONPATH=src $(PY) -m credit_risk

.PHONY: setup ingest clean eda features pd survival lgd el ifrs9 pricing capital stress validate \
	export-web web-install web-test web-build test lint all

setup:
	/opt/homebrew/bin/python3.11 -m venv .venv
	.venv/bin/pip install -q --upgrade pip
	.venv/bin/pip install -q -r requirements.txt

ingest:
	$(RUN).ingest
clean:
	$(RUN).clean
eda:
	$(RUN).eda
features:
	$(RUN).features
pd:
	$(RUN).pd_scorecard
	$(RUN).pd_gbm
	$(RUN).calibration
	$(RUN).explain
	$(RUN).pd_report
survival:
	$(RUN).survival
lgd:
	$(RUN).lgd
el:
	$(RUN).ead
	$(RUN).expected_loss
ifrs9:
	$(RUN).ifrs9
pricing:
	$(RUN).pricing
capital:
	$(RUN).capital
stress:
	$(RUN).stress
	$(RUN).montecarlo
validate:
	$(RUN).validation
export-web:
	$(RUN).export_web
web-install:
	cd web && npm install
web-test:
	cd web && npm run lint && npm run typecheck && npm run test && npx playwright test
web-build:
	cd web && npm run build
test:
	PYTHONPATH=src $(PY) -m pytest -q
lint:
	.venv/bin/ruff check src tests

# capital runs before pricing so pricing uses the Basel K; pricing is re-run after capital
all: ingest clean eda features pd lgd el survival capital pricing ifrs9 stress validate export-web web-test
