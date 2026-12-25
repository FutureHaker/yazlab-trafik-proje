FROM python:3.12-slim
WORKDIR /app
COPY sim/requirements.txt sim/
RUN pip install --no-cache-dir -r sim/requirements.txt
COPY sim sim
COPY control control
CMD ["python", "-m", "sim.producer"]
