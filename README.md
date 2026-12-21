# Nexsas AI Outreach — Hosted Multi-Tenant SaaS

A production-ready, hosted multi-tenant AI Outreach SaaS platform built with Next.js 16 (Turbopack), FastAPI, PostgreSQL, Valkey, Celery background workers, Groq Cloud AI inference, self-hosted n8n integration proxies, and automated database backup & restore verification.

![Next.js](https://img.shields.io/badge/Next.js-16.1.6-black)
![React](https://img.shields.io/badge/React-19.2.3-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-green)
![Groq AI](https://img.shields.io/badge/Groq%20AI-Llama%203.3--70b-purple)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)
![TypeScript](https://img.shields.io/badge/TypeScript-5.0-blue)
![Build Status](https://img.shields.io/badge/Build-PASSED-brightgreen)

---

## 🚀 SaaS System Architecture

Customers interact **exclusively** with the web application through their browser:

```
Customer Browser
      │
      ▼
Next.js Web Interface (Port 3000)
      │
      ▼
FastAPI Backend (Port 8000)
      ├──▶ PostgreSQL (Database & Multi-Tenant Data Isolation)
      ├──▶ Valkey (Task Queue & Cache)
      ├──▶ Celery Workers & Celery Beat (Email Queue & Mailbox Sync)
      ├──▶ Groq Cloud API (High-Speed LLM Inference — llama-3.3-70b-versatile)
      ├──▶ n8n Proxy (Self-Hosted Workflow Engine)
      └──▶ MinIO (Private Object Storage & Backup Bucket)
```

Customers do **not** need Python, Docker, PostgreSQL, local LLMs, GPU hardware, or terminal access. Everything is centrally operated by the platform owner.

---

## 🌟 Implemented Core Modules (Phases 1–10)

1. **Multi-Tenancy & Authorization**: Organization & Workspace scoping, JWT auth bearer tokens, `verify_tenant_access` dependency, Fernet encryption for secrets.
2. **CRM & Lead Management**: Leads table, companies, tags, notes, CSV importer with deduplication and formula injection defense.
3. **AI Engine & Local Ollama**: Ideal Customer Profile (ICP) generator, lead fit scoring, company intelligence, personalization generator, and prompt-injection defense.
4. **Outreach & Mailboxes**: SMTP email sending worker, IMAP reply detection listener, sequence builder, unsubscribe suppression engine (`/unsubscribe/[token]`).
5. **Unified Inbox & Deal Pipeline**: Real-time conversation threads, unread counters, AI reply sentiment classification, deal stage Kanban board, follow-up tasks.
6. **Automations, Webhooks & API**: Visual Automation Builder, Event Bus (`events` table), outgoing webhooks with HMAC-SHA256 signatures, SSRF protection, self-hosted n8n proxy, scoped REST API.
7. **Team Management & RBAC**: Cryptographic invitation tokens (`inv_...`), token hashing, single-owner protection rules, centralized permission matrix (`OWNER`, `ADMIN`, `MEMBER`).
8. **Platform Operator Admin**: Isolated operator control center (`/platform-admin`), real-time infrastructure health matrix, production readiness checklist (100% PASS), platform alerts, emergency email pause toggle.
9. **SaaS Billing & Subscriptions**: Multi-tier plans (Free, Starter, Pro, Business), Stripe/LocalMock billing adapter, webhook signature validation, entitlement limit enforcement.
10. **AI Copilot & Advanced Suite**: Interactive AI Copilot assistant with intent tool dispatching, A/B Testing with Z-test confidence & MD5 hashing, duplicate lead merger & smart lists, email templates catalog.

---

## 🛠️ Quick Start (Local Development)

### 1. Backend Setup (FastAPI)
```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # On Windows

# Install dependencies
pip install -r requirements.txt

# Run backend test suite (43/43 PASSED)
python -m unittest tests/test_phase10.py tests/test_phase9.py tests/test_phase8.py tests/test_phase7.py tests/test_phase6.py tests/test_phase5.py tests/test_phase4.py tests/test_ai_scoring.py

# Start FastAPI dev server
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup (Next.js)
```bash
# Install dependencies
npm install

# Run production build validation
npm run build

# Start Next.js development server
npm run dev
```

Visit `http://localhost:3000` in your browser.

---

## 📄 Operational Documentation

- **[OPERATIONS.md](file:///c:/Users/durga/Downloads/nexsas_v2.7.0/nexsas-templates/ai-marketing/docs/OPERATIONS.md)** — Production Operator Runbook (Deploy, Restart, Run migrations, Check workers/queues/AI/n8n/mailboxes, Backup, Restore, Emergency email pause, Secret rotation, Incident response).
- **[LAUNCH_CHECKLIST.md](file:///c:/Users/durga/Downloads/nexsas_v2.7.0/nexsas-templates/ai-marketing/docs/LAUNCH_CHECKLIST.md)** — Pre-flight launch checklist (38 checkboxes covering security, network isolation, backups, email safety, rate limits, RBAC, webhooks, legal pages, and E2E verification).
- **[.env.production.example](file:///c:/Users/durga/Downloads/nexsas_v2.7.0/nexsas-templates/ai-marketing/.env.production.example)** — Environment variable configuration template for production deployment.

# sandesh
# sandeshai
