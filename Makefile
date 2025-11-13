.PHONY: help install test run dashboard clean lint format

help:
	@echo "FAI-Farm Makefile Commands:"
	@echo "  make install    - Install dependencies"
	@echo "  make test       - Run all tests"
	@echo "  make run        - Run simulation (small scenario)"
	@echo "  make dashboard  - Launch Streamlit dashboard"
	@echo "  make clean      - Clean generated files"
	@echo "  make lint       - Run code linting"
	@echo "  make format     - Format code"

install:
	pip install -r requirements.txt

test:
	pytest tests/ -v

test-cov:
	pytest tests/ --cov=. --cov-report=html --cov-report=term

run:
	python run.py --scenario small

run-medium:
	python run.py --scenario medium

run-large:
	python run.py --scenario large

run-no-csp:
	python run.py --scenario medium --no-csp

run-no-pddl:
	python run.py --scenario medium --no-pddl

run-ablation:
	python run.py --scenario medium --no-csp --no-pddl

dashboard:
	streamlit run dashboard/app_streamlit.py

api:
	python app/api.py

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	rm -rf .pytest_cache
	rm -rf htmlcov
	rm -rf .coverage
	rm -rf data/simulation_results.csv
	rm -rf data/reasoning_trace.txt
	rm -rf data/simulation.log

lint:
	@echo "Linting not configured - install flake8 or pylint if needed"

format:
	@echo "Formatting not configured - install black if needed"

.DEFAULT_GOAL := help
