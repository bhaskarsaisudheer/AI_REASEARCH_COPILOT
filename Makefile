.PHONY: test api web

test:
	cd backend && .venv/bin/python -m pytest -q

api:
	cd backend && .venv/bin/python -m uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm run dev
