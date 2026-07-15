# AIVOA Ai - AI-First HCP CRM Module

An AI-powered CRM for logging Healthcare Professional (HCP) interactions. Uses a chat-based interface where an AI assistant automatically extracts details from conversations and fills in the interaction form.

## Project Structure

```
AIVOA Ai/
├── frontend/          # React app (Vite)
│   ├── src/
│   │   ├── App.jsx         # Main page component
│   │   ├── main.jsx        # Entry point
│   │   ├── index.css       # All styles
│   │   └── store/
│   │       └── store.js    # Redux state management
│   └── index.html
├── backend/           # Python FastAPI server
│   └── app/
│       ├── main.py         # API endpoints
│       ├── agent.py        # LangGraph AI agent
│       ├── models.py       # Database models
│       └── database.py     # Database setup
└── README.md
```

## How to Run

### Backend (Python)

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API server runs at `http://localhost:8000`.

### Frontend (React)

```bash
cd frontend
npm install
npm run dev
```

The app opens at `http://localhost:5173`.

## Features

- AI chat assistant that extracts interaction details from natural language
- Auto-fills HCP form fields (name, specialty, clinic, sentiment, products, etc.)
- Saves interaction logs to a SQLite database
- View history of all saved interactions
- Offline mock mode for testing without API key
- Groq API integration for real LLM processing
