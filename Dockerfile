# ÉTAPE 1 : l'atelier
# partir d'une image avec Python
FROM python:3.13-slim AS construction
# se placer dans le dossier de l'application
WORKDIR /app
# copier la liste des bibliothèques
COPY pyproject.toml uv.lock ./
# ajouter l'outil uv, pris dans son image officielle
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /bin/uv
# installer les bibliothèques (sans ton code)
RUN uv sync --locked --no-dev --no-install-project
# copier le code et les contrats
COPY src/ src/
COPY data/contracts/ data/contracts/
COPY ui/ ui/
COPY .streamlit/config.toml .streamlit/
# installer ton code
RUN uv sync --locked --no-dev



# ÉTAPE 2 : l'image livrée
FROM python:3.13-slim
WORKDIR /app
COPY --from=construction /app /app

# créer un utilisateur ordinaire
RUN useradd --system appuser
# créer le dossier des PDF déposés et le donner à cet utilisateur
RUN mkdir -p data/depots && chown appuser data/depots
# à partir d'ici, tout s'exécute avec cet utilisateur
USER appuser

# au démarrage, lancer l'API
CMD ["/app/.venv/bin/uvicorn", "remboursement.api.app:app", "--host", "0.0.0.0"]
