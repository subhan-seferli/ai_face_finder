# AI Face Finder (razılıq əsaslı)

## 1-ci mərhələ: quruluş və modellər

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
docker compose up -d db     # pgvector-lu PostgreSQL

# .env dəyişənlərini yüklə (Linux/Mac): export $(grep -v '^#' .env | xargs)
python manage.py makemigrations accounts gallery search
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Admin: http://127.0.0.1:8000/admin/
