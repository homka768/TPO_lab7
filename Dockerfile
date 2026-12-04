FROM jenkins/jenkins:lts

USER root

RUN apt-get update && apt-get install -y \
    qemu-system-arm \
    ipmitool \
    chromium \
    chromium-driver \
    python3 \
    python3-pip \
    python3-venv \
    curl \
    wget \
    gnupg \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv && \
    /opt/venv/bin/pip install --upgrade pip && \
    /opt/venv/bin/pip install pytest pytest-html requests urllib3 selenium locust

ENV PATH="/opt/venv/bin:$PATH"

USER jenkins
