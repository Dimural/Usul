.PHONY: venv install run seed

venv:
	cd backend && python3 -m venv .venv

install:
	cd backend && . .venv/bin/activate && pip install -r requirements.txt

run:
	cd backend && . .venv/bin/activate && uvicorn app.main:app --reload

seed:
	cd backend && . .venv/bin/activate && PYTHONPATH=. python scripts/seed.py
