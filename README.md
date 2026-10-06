# PredictiveBudgetingApp

An explainable AI predictive budgeting prototype for university students.

## What is included

- Expo React Native mobile app for Android and iOS.
- FastAPI backend with typed request/response models.
- PostgreSQL persistence through SQLAlchemy.
- Forecasting, anomaly-review, evidence, and recommendation services.
- Local device notifications through Expo Notifications and in-app attention cards.
- Data export, deletion, retention information, and model transparency screens.
- Docker Compose for the backend and database.
- Beginner-friendly documentation in `docs/HANDBOOK.md` and a file-by-file map in `docs/PROJECT_MAP.md`.

## Quick start

1. Install Docker Desktop, Node.js 20.19+, and VS Code.
2. Open this folder in VS Code.
3. Copy `.env.example` to `.env` if you want to change settings.
4. Start the backend and database:

   ```powershell
   docker compose up -d --build
   ```

5. In a second terminal, start the Expo app:

   ```powershell
   cd frontend
   npx --no-install expo start --lan --clear
   ```

6. Press `a` for an Android emulator or scan the QR code with Expo Go. For a physical phone, set `EXPO_PUBLIC_API_URL` in `frontend/.env` to the computer's LAN IP.

Read the handbook before changing the architecture or adding authentication.

## Prototype boundaries

This version uses one local demo user. It does not connect to banks or execute payments. Model output is decision support, not financial advice. Anomaly scores are review signals, not fraud decisions.
