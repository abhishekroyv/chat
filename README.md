# chat-p

## Backend database

The backend uses SQLite and creates `backend/chat.db` automatically. It does
not require a separate database server or credentials. Set `DB_PATH` only if
you want to store the database file at a different location.

Run the backend with:

```sh
python backend/app.py
```
