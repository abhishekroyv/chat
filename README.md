# chat-p

## Backend database

For local development, the backend uses SQLite and creates `backend/chat.db`
automatically. Set `DB_PATH` to change its location. For MySQL/TiDB, set
`DB_HOST`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME`; `DB_PORT` defaults to
`4000`. The configured database must already exist. Set `DB_SSL_CA` when your
provider supplies a CA certificate. Tables and additive column migrations are
applied at startup.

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
origin before building. Signed-in users can search the directory, start private
chats, create public group rooms, reply, react, and see typing, presence, unread
counts, and message delivery/read receipts.
