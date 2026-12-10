Reishi

A lightweight, full-stack web application designed for [briefly describe core purpose, e.g., real-time collaboration / task tracking / analytics].

Features

• User Authentication: Secure account registration and login flow.
• Interactive Dashboard: Clean, responsive interface built for fast navigation.
• REST API & Real-Time Updates: Seamless data syncing between the client and server.

Tech Stack

• Frontend: React, Vite
• Backend: Python, Flask
• Database: SQLite / MySQL

Getting Started


1. Start the Backend

bash
cd backend
pip install -r requirements.txt
python app.py
Use code with caution.

2. Start the Frontend

bash
cd frontend
npm install
npm run dev
Use code with caution.

Environment Variables

Create a .env file in the root or backend directory and configure the following keys:
• SECRET_KEY — Secret key for session management
• JWT_SECRET_KEY — Key used to sign authentication tokens
• DATABASE_URL — Connection string or path to your database
