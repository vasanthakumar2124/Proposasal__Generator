# ProposIQ

AI-powered RFP & Proposal Generation Platform.

## Project Structure

```text
ProposIQ/
├── backend/              # FastAPI API, LangGraph/business engines, Celery worker, PDF/DOCX/PPTX export, pytest suite
├── frontend/             # React + Vite + TypeScript UI (Tailwind CSS, Vitest)
├── docs/                 # Architecture and design documentation
├── .github/              # GitHub Actions CI workflows
├── venv/                 # Local Python virtual environment (gitignored)
├── docker-compose.yml    # Local containerized stack
├── render.yaml           # Render Blueprint (API + Celery worker + Redis)
└── .env.example          # Environment variable template
```

## Local Development

### Backend & Worker
1. Activate `venv` and copy `.env.example` to `backend/.env` with your MongoDB, Redis, JWT, and LLM keys.
2. Start the API server from `backend/`:
   ```bash
   ../venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. Start the Celery worker from `backend/`:
   ```bash
   ../venv/Scripts/python.exe -m celery -A app.workers.celery_app worker --loglevel=info --pool=solo -Q proposalcraft
   ```

### Frontend
From `frontend/`:
```bash
npm install
npm run dev
```

## Deployment
- **Render (Backend + Worker + Redis):** Connect this repo using `render.yaml` (`backend/Dockerfile` includes WeasyPrint system libraries).
- **Vercel (Frontend):** Import this repo with Root Directory `frontend`, Build Command `npm run build`, Output Directory `dist`, and `VITE_API_URL=https://<render-api-url>/api/v1`. `frontend/vercel.json` handles SPA route rewrites.
