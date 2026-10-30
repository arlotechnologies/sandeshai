# 🚀 Phase 12 — Ollama to Groq AI Migration Audit & Architecture Document

> This document details the complete migration of the Nexsas AI Outreach SaaS platform from local Ollama LLM inference to server-side Groq Cloud API inference.

---

## 1. Executive Summary & Objective

- **Goal**: Transition 100% of AI functionality from local Ollama dependencies (`http://localhost:11434`, containerized model pulls, GPU requirements) to high-speed cloud inference using the **Groq API** (`groq` Python SDK).
- **Security Mandate**: `GROQ_API_KEY` is maintained **strictly on the backend**. No client-side code (`NEXT_PUBLIC_*`), React components, or browser requests ever touch or expose the Groq key.
- **Production Readiness**: Deployed SaaS operates cloud-autonomously without any reliance on local developer machines or localhost services.

---

## 2. Comprehensive Ollama Reference Audit

The codebase search identified Ollama references across 35+ files:

### Backend Services & API Handlers
- `backend/app/config.py`: `ollama_base_url`, `ollama_model` configuration properties.
- `backend/app/ai/providers/ollama.py`: `OllamaProvider` implementation.
- `backend/app/ai/provider.py`: `AIProviderFactory` routing to Ollama.
- `backend/app/api/v1/integrations.py`: Integrations health monitoring for Ollama.
- `backend/app/api/v1/ai.py`: ICP, Lead scoring, email drafting, and reply classification endpoints.
- `backend/app/api/v1/copilot.py`: AI Copilot chat & tool execution handler.
- `backend/app/services/reply_classification.py`: Email reply categorization service.
- `backend/app/services/personalization.py`: Outreach personalization generator.
- `backend/app/services/campaign_intelligence.py`: Campaign analytics recommendation engine.
- `backend/app/worker.py`: Celery background tasks for bulk lead enrichment and AI reply processing.

### Environment & Docker Infrastructure
- `.env.example`: `OLLAMA_BASE_URL`, `OLLAMA_MODEL`.
- `.env.production.example`: Production Ollama service URLs.
- `backend/.env`: Local environment settings.
- `docker-compose.yml`: `ollama` container definition and service links.

### Frontend Components & Mock Data
- `src/components/app/sidebar/sidebar.tsx`: `Ollama` badge in AI & ICP Builder navigation.
- `src/app/(app)/dashboard/page.tsx`: Banner description referencing Ollama.
- `src/app/(app)/copilot/page.tsx`: System description & badge referencing self-hosted Ollama.
- `src/app/(app)/onboarding/page.tsx`: Onboarding setup text.
- `src/app/(app)/settings/integrations/page.tsx`: Local Ollama integration card.
- `src/app/(app)/settings/page.tsx`: System settings tab.
- `src/app/(app)/platform-admin/system/page.tsx` & `readiness/page.tsx`: System health monitoring cards.
- `src/app/(app)/inbox/page.tsx` & `templates/page.tsx` & `leads/[id]/page.tsx`: UI labels.
- `src/data/mock-outreach-data.ts`, `mock-campaigns-data.ts`, `mock-automations-data.ts`, `mock-inbox-data.ts`: Mock activity and workflow descriptions.

### Documentation
- `README.md`, `docs/SYSTEM_AUDIT.md`, `docs/FINAL_SYSTEM_AUDIT.md`.

---

## 3. Target Groq Architecture

```
User Browser
    │
    ▼
Next.js Frontend (No API Key)
    │
    ▼
FastAPI Backend (REST API)
    │
    ▼
AIService / GroqProvider (app/ai/providers/groq.py)
    │
    ▼ [HTTPS with GROQ_API_KEY]
Groq Cloud API (llama-3.3-70b-versatile / llama-3.1-8b-instant)
    │
    ▼
Pydantic Structured Validation (Zero free-form fallback)
    │
    ▼
Database / Workspaces / Celery
```

---

## 4. Configuration Requirements

Backend environment variables in `backend/app/config.py` and `.env`:

```env
# Groq AI Configuration
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_TIMEOUT_SECONDS=30.0
GROQ_MAX_RETRIES=3
AI_MAX_CONCURRENT_REQUESTS=10
```

---

## 5. Security & Isolation Safeguards

1. **Server-Side Key Isolation**: `GROQ_API_KEY` is loaded exclusively by Pydantic `Settings` in FastAPI / Celery background processes.
2. **Tenant Scoping**: All prompts and tool invocations sanitize user input and include `workspace_id` parameters to prevent prompt injection or cross-tenant context leaks.
3. **Graceful Fallback (`AI_NOT_CONFIGURED`)**: If `GROQ_API_KEY` is absent or invalid, non-AI features remain 100% operational, and AI APIs return controlled `AI_NOT_CONFIGURED` status codes rather than crashing.
