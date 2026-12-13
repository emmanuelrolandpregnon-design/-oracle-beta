FROM python:3.11-slim-bookworm

WORKDIR /opt/oracle

RUN groupadd --system oracle && useradd --system --gid oracle --uid 10001 --no-create-home oracle

COPY apps/api apps/api
COPY apps/web apps/web
COPY packages/simulation_core packages/simulation_core
COPY scripts/run_beta.py scripts/run_beta.py
COPY ORACLE_Immersif.html ORACLE_Immersif.html
COPY jeu-communes.html jeu-communes.html

ENV PYTHONPATH=/opt/oracle/packages/simulation_core:/opt/oracle \
    PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["python3", "scripts/run_beta.py"]
