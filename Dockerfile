FROM python:3.11-slim-bookworm

WORKDIR /opt/oracle

RUN groupadd --system oracle && useradd --system --gid oracle --uid 10001 --no-create-home oracle

COPY bundle/ /tmp/oracle-bundle/
RUN cat /tmp/oracle-bundle/part* | base64 -d > /tmp/oracle-runtime.tar.gz \
    && tar -xzf /tmp/oracle-runtime.tar.gz -C /opt/oracle \
    && rm -rf /tmp/oracle-bundle /tmp/oracle-runtime.tar.gz

ENV PYTHONPATH=/opt/oracle/packages/simulation_core:/opt/oracle \
    PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["python3", "scripts/run_beta.py"]
