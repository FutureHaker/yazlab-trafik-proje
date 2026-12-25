FROM python:3.12-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglu1-mesa libx11-6 libxext6 libxft2 libxrandr2 libxcursor1 libxi6 libgomp1 libatomic1 \
    && rm -rf /var/lib/apt/lists/*
COPY sim/requirements.txt sim/
RUN pip install --no-cache-dir -r sim/requirements.txt
ENV LD_LIBRARY_PATH=/usr/local/lib/python3.12/site-packages/sumo_data/.libs
RUN ldd /usr/local/lib/python3.12/site-packages/sumo/bin/netconvert && netconvert --version && sumo --version
COPY sim sim
COPY control control
CMD ["python", "-m", "sim.producer"]
