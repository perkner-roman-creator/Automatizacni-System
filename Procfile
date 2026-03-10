web: cd python-automation-toolkit && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 4
worker: cd python-automation-toolkit && python -m celery -A app.scheduler worker --loglevel=info
release: cd python-automation-toolkit && python app/database.py
