# 🌙 Lucid AI — Your Personalized Lucid Dreaming Coach

<div align="center">
  <p>
    <strong>Unlock the power of your subconscious mind.</strong>
  </p>
  <p>
    Lucid AI is a personalized, AI-driven coach that learns from your dream data and adapts its strategy over time to help you achieve and master lucid dreaming.
  </p>
  <p>
    <a href="#features">Features</a> •
    <a href="#tech-stack">Tech Stack</a> •
    <a href="#getting-started">Getting Started</a> •
    <a href="#project-structure">Architecture</a>
  </p>
</div>

---

## 🌟 What is Lucid AI?

Lucid dreaming is the ability to become aware that you are dreaming while in a dream, allowing you to explore your subconscious and even control the dream environment. However, learning to lucid dream often involves trial and error with various techniques (MILD, WILD, WBTB, etc.).

**Lucid AI** changes the game by acting as your personal dream coach:
1. **It Logs:** You record your dreams, sleep quality, and daily habits.
2. **It Analyzes:** Using machine learning and Google's Gemini AI, it identifies patterns in your dream data.
3. **It Adapts:** It recommends personalized techniques that are statistically most likely to work *for you* based on your historical success rates.

## ✨ Key Features

- 📓 **Intelligent Dream Journal**: Log your dreams with tags, lucidity levels, and emotional sentiment.
- 🧠 **AI Dream Interpretation**: Leverage Gemini AI to uncover hidden meanings and recurring themes in your dreams.
- 📈 **Personalized ML Models**: Trains a unique Scikit-learn model on your personal data to predict your likelihood of lucidity.
- 🎯 **Adaptive Coaching**: Recommends specific reality checks and induction techniques tailored to your current progress.
- 📊 **Rich Visualizations**: Interactive Plotly charts to track your sleep patterns and lucidity frequency over time.
- 🔒 **Privacy First**: Secure authentication ensures your highly personal dream data remains private.

---

## 🛠️ Tech Stack

Lucid AI is built with a modern, robust, and scalable Python ecosystem.

| Layer | Technology | Description |
|---|---|---|
| **Frontend** | Streamlit | Rapid, interactive data-driven UI |
| **Backend** | Python 3.11+ | Core logic and API integration |
| **Database** | PostgreSQL + pgvector | Relational data and vector embeddings |
| **ORM & DB** | SQLAlchemy 2.0 & Alembic | Database interactions and migrations |
| **AI / LLM** | Google Gemini | Flash/Pro for text, Embedding-001 for search |
| **Machine Learning**| Scikit-learn | Personalized predictive modeling |
| **Visualization**| Plotly | Interactive charting |
| **Authentication** | JWT + bcrypt | Secure user sessions |

---

## 🚀 Getting Started

Follow these steps to get a local instance of Lucid AI up and running.

### Prerequisites

- **Python 3.11+** installed on your machine.
- **PostgreSQL 15+** with the `pgvector` extension enabled.
- A **Google Gemini API key** (Get one for free at [Google AI Studio](https://aistudio.google.com)).

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/lucid-ai.git
cd lucid-ai
```

### 2. Set Up Virtual Environment

It is highly recommended to use a virtual environment to manage dependencies.

```bash
python -m venv .venv

# On macOS/Linux:
source .venv/bin/activate
# On Windows:
.venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Environment Configuration

Copy the example environment file and fill in your secrets.

```bash
cp .env.example .env
```

Open `.env` and configure the essential variables:
- `DATABASE_URL`: Your PostgreSQL connection string.
- `SECRET_KEY` & `JWT_SECRET_KEY`: Generate secure random strings for these.
- `GEMINI_API_KEY`: Your key from Google AI Studio.

### 4. Database Setup

Ensure PostgreSQL is running, then create the required databases:

```sql
-- Connect to your PostgreSQL instance (e.g., via psql) and run:
CREATE DATABASE lucid_ai;
CREATE DATABASE lucid_ai_test; -- Required for running tests
```

Apply the database migrations to create the schema:

```bash
alembic upgrade head
```

*(Optional)* Seed the database with demo data to test the platform immediately:

```bash
python -m database.seed
# Demo Credentials -> Email: demo@lucidai.app | Password: demo1234
```

### 5. Launch the Application

Start the Streamlit frontend server:

```bash
streamlit run frontend/app.py
```

The app will be available in your browser, typically at `http://localhost:8501`.

---

## 🧪 Running Tests

To ensure everything is working correctly, you can run the Pytest suite. Ensure the `lucid_ai_test` database exists.

```bash
# Run all tests
pytest

# Run tests with coverage report
pytest --cov=. --cov-report=term-missing
```

---

## 📂 Architecture & Project Structure

The codebase is organized modularly to separate concerns (UI, Business Logic, DB, AI).

```text
lucid-ai/
├── frontend/        # Streamlit UI pages and components
├── services/        # Core business logic (Auth, Users, Dreams)
├── ai/              # Google Gemini integrations & Prompt engineering
├── ml/              # Scikit-learn pipelines & Feature engineering
├── database/        # DB Session management & Seeding scripts
├── models/          # SQLAlchemy ORM definitions
├── schemas/         # Pydantic validation models
├── visualizations/  # Plotly chart generation
├── jobs/            # Scheduled background tasks (e.g., model retraining)
├── utilities/       # Shared helper functions
├── config/          # Application configuration and constants
├── auth/            # JWT generation and verification
├── tests/           # Comprehensive Pytest suite
└── assets/          # Static assets (CSS styling, Images)
```

---

## 🔮 Future Roadmap

We are continuously evolving Lucid AI. Check our [`implementation_plan.md`](.gemini/implementation_plan.md) for detailed technical milestones. Upcoming features include:
- Audio dream recording and automatic transcription.
- Advanced clustering of dream signs.
- Mobile-responsive UI optimizations.

---
*Sweet dreams and happy lucid exploring! 🌌*
