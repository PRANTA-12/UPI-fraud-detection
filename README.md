# SENTINEL — Real-Time Fraud Detection & Risk Intelligence

**An end-to-end machine learning platform for real-time transaction risk scoring, fraud investigation, and model intelligence.**

SENTINEL combines machine learning, event-driven processing, explainable AI, and a web-based monitoring dashboard to demonstrate how a modern fraud detection system can be designed and operated.

The platform uses **XGBoost** for fraud-risk prediction, **SHAP** for model explanations, **Redis Streams** for transaction processing, **FastAPI** for backend services, and **PostgreSQL** for persistent storage.

> **Research disclaimer:** SENTINEL is a UPI-style fraud detection research prototype trained on the public Credit Card Fraud Detection dataset. It does not use genuine UPI transaction data and has not been validated for production banking or payment systems.

---

## Project at a Glance

| Component | Implementation |
|---|---|
| Machine Learning | XGBoost, scikit-learn |
| Explainable AI | SHAP / TreeSHAP |
| Backend | FastAPI, Pydantic |
| Database | PostgreSQL 16 |
| Event Streaming | Redis Streams, Pub/Sub |
| Experiment Tracking | MLflow (optional) |
| Frontend | HTML, CSS, JavaScript, Chart.js |
| Authentication | JWT, role-based access control |
| Database Migrations | Alembic |
| Deployment | Docker Compose |
| Testing & CI | Pytest, Ruff, GitHub Actions |

## Key Features

- **Fraud risk prediction:** Score incoming transactions using a versioned XGBoost model.
- **Explainable predictions:** Use SHAP to understand which features influence a prediction.
- **Real-time processing:** Process transactions through Redis Streams and consumer groups.
- **Reliable message handling:** Support retries, idempotent processing, and a dead-letter queue.
- **Fraud investigation:** Inspect individual transactions and their prediction explanations.
- **Model intelligence:** Review model versions, metrics, feature importance, and drift indicators.
- **Live monitoring:** Track transaction activity and system status through a dashboard.
- **Secure API access:** JWT authentication and role-based permissions.
- **Experiment tracking:** Optionally record model parameters, metrics, and artifacts with MLflow.

## System Architecture

```mermaid
flowchart LR
    A["Transaction Source<br/>Replay Producer"] --> B["Redis Streams"]
    B --> C["Fraud Consumer"]
    C --> D["Feature Engineering"]
    D --> E["XGBoost Model"]
    E --> F["Risk Scoring"]
    F --> G["PostgreSQL"]
    F --> H["Redis Pub/Sub"]
    H --> I["FastAPI"]
    G --> I
    I --> J["Monitoring Dashboard"]
    I --> K["WebSocket"]
    C --> L["Dead-Letter Queue"]
```

The current implementation uses a replay producer as its transaction source. The ingestion contract is designed to be source-agnostic, allowing a future integration with an appropriate transaction provider.

## Machine Learning Pipeline

SENTINEL uses the public **Credit Card Fraud Detection** dataset.

Dataset characteristics:

- Total transactions: 284,807
- Fraudulent transactions: 492
- Input features include anonymised `V1–V28` columns.
- The dataset does not contain genuine UPI transaction records.

### Model development

The training workflow includes:

1. Data loading and preprocessing.
2. Duplicate removal.
3. Temporal train/test splitting.
4. Feature engineering.
5. Model comparison and cross-validation.
6. Hyperparameter tuning.
7. Threshold selection.
8. Model evaluation and artifact generation.
9. Optional MLflow experiment tracking.

### Model evaluation

The following results are documented for the current model evaluation.

| Model | Test PR-AUC | Test Recall | Test Precision |
|---|---:|---:|---:|
| Logistic Regression | 75.3% | 91.9% | 2.3% |
| Random Forest | 79.9% | 71.6% | 98.1% |
| XGBoost (default) | 79.2% | 75.7% | 81.2% |
| **XGBoost (deployed)** | **78.6%** | **75.7%** | **76.7%** |

### Deployed model metrics

| Metric | Result |
|---|---:|
| Precision | 76.7% |
| Recall | 75.7% |
| F1-score | 76.2% |
| ROC-AUC | 98.3% |
| PR-AUC | 78.6% |
| Decision threshold | 0.395 |

The deployed model uses a threshold selected using out-of-fold training predictions, subject to a minimum precision constraint.

**Evaluation considerations:** The held-out test period contains only 74 fraud cases. Metrics should therefore be interpreted with appropriate caution. These results are dataset-specific and do not establish performance on real UPI transactions.

## Technology Architecture

### Backend and API
FastAPI provides REST endpoints, authentication, transaction operations, model information, and WebSocket communication.

### Streaming infrastructure
Redis Streams provides transaction queues and consumer groups. Failed messages can be retried and moved to a dead-letter stream for recovery.

### Database
PostgreSQL stores transactions, fraud predictions, user information, audit records, and system settings. Alembic manages database migrations.

### Model management
Models are stored as versioned native XGBoost JSON artifacts. A model registry identifies the active version. MLflow provides optional experiment tracking; it is not the deployed model-serving mechanism.

### Explainability
SHAP provides feature-level explanations to help investigate individual predictions.

## Dashboard

The SENTINEL dashboard provides seven main areas:

1. Executive Overview
2. Live Transaction Monitoring
3. Fraud Intelligence Analytics
4. Transaction Investigation Center
5. AI Model Intelligence
6. System Health
7. Settings

The dashboard separates model predictions from replayed ground-truth labels to make evaluation easier to interpret.

## Getting Started

### Prerequisites

- Python 3.12
- Docker Desktop and Docker Compose
- Git
- Kaggle Credit Card Fraud Detection dataset (`creditcard.csv`)

### 1. Clone the repository

```bash
git clone https://github.com/PRANTA-12/UPI-fraud-detection.git
cd UPI-fraud-detection
```

### 2. Configure environment variables

Generate a local environment file:

```bash
python scripts/generate_env.py
```

This creates a local `.env` file with generated secrets. Keep this file private and never commit it.

Alternatively:

```bash
cp .env.example .env
```

If using the second method, configure the required passwords and security settings before starting the application.

### 3. Add the dataset

Place the downloaded Kaggle dataset in the project root:

```text
creditcard.csv
```

The dataset is excluded from Git.

### 4. Start the Docker services

```bash
docker compose up -d --build
```

### 5. Load the dataset

```bash
docker compose --profile tools run --rm loader
```

The loader is designed to be idempotent.

### 6. Access the application

| Service | URL |
|---|---|
| Dashboard | http://localhost:8001/app/ |
| API Documentation | http://localhost:8001/docs |
| Health Endpoint | http://localhost:8001/health |

Sign in using the administrator credentials generated during environment setup.

## Training a New Model

To train a new model version:

```bash
python -m ml.train --csv creditcard.csv
```

The training workflow generates versioned model artifacts under:

```text
models/
├── registry.json
└── versions/
    └── v1/
        ├── model.json
        ├── metadata.json
        ├── metrics.json
        ├── importance.json
        └── drift_reference.json
```

MLflow tracking is optional. To skip it:

```bash
python -m ml.train --csv creditcard.csv --no-mlflow
```

## Testing and Code Quality

The project includes automated tests for model behavior, API functionality, database operations, authentication, streaming, and WebSocket behavior.

Run the test suite:

```bash
python -m pytest -q
```

Run Ruff:

```bash
ruff check . --select F,E9
```

The latest local verification completed with **95 passing tests** and no Ruff errors.

GitHub Actions provides an automated CI workflow for linting and tests.

## Security and Reliability

The implementation includes:

- Environment-based secret configuration.
- JWT authentication and role-based authorization.
- Database migrations.
- Idempotent transaction processing.
- Bounded message retries.
- Dead-letter queue recovery.
- Health checks and system monitoring.
- Protected production configuration.

For production-oriented deployment, configure strong secrets, HTTPS, appropriate CORS origins, authenticated legacy endpoints, and managed database and Redis services.

## Current Limitations

SENTINEL is a research and portfolio prototype, not a production payment security system.

- The model is trained on public credit-card transaction data, not genuine UPI data.
- Dataset-specific evaluation does not guarantee performance on real payment traffic.
- The held-out fraud sample is relatively small.
- The replay producer is a simulation of transaction ingestion.
- Real-world deployment would require representative data, independent validation, operational monitoring, and security review.

## Future Improvements

- Integrate a legitimate UPI-style transaction data source.
- Evaluate models on representative transaction data.
- Improve drift monitoring using real incoming traffic.
- Add additional model comparison and calibration experiments.
- Strengthen deployment automation and observability.
- Evaluate the system under realistic transaction loads.

## Repository Structure

```text
SENTINEL/
├── api/                 # FastAPI routes and WebSocket services
├── core/                # Configuration, database, security and model logic
├── ml/                  # Model training and MLflow tracking
├── models/              # Model registry and versioned artifacts
├── migrations/          # Alembic database migrations
├── streaming/           # Redis producer, consumer and DLQ recovery
├── static/              # Dashboard frontend
├── scripts/             # Environment, user and operational utilities
├── tests/               # Automated test suite
├── docs/                # Technical documentation and audit reports
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-ml.txt
├── requirements-dev.txt
└── README.md
```

## Author

**Pranta Pratap Ghosh**

B.Tech — Computer Science and Engineering

GitHub: [PRANTA-12](https://github.com/PRANTA-12)

---

*Built as a machine learning and software engineering portfolio project to explore real-time fraud detection, explainable AI, event-driven systems, and backend engineering.*