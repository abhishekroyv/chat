# chat-p

## Backend database

The backend uses SQLite and creates `backend/chat.db` automatically. It does
not require a separate database server or credentials. Set `DB_PATH` only if
you want to store the database file at a different location.

For deployments, set stable `SECRET_KEY` and `JWT_SECRET_KEY` environment
variables. If omitted, the backend generates a key at startup and existing
sessions will need to sign in again after a restart.

Run the backend with:

```sh
python backend/app.py
```

## Run the application

Start the backend, then run the frontend in a second terminal:

```sh
cd frontend
npm install
npm run dev
```

The Vite development server proxies API and Socket.IO requests to the backend
on port 5000. For a separately hosted backend, set `VITE_API_URL` to its
origin before building. The frontend supports account registration and login,
then lets signed-in users join a room by name and exchange live messages.
