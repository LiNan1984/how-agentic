FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive DISPLAY=:1 LANG=C.UTF-8 HOME=/workspace/home
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 chromium xvfb x11vnc novnc websockify fluxbox xterm \
    fonts-noto-cjk ca-certificates procps x11-utils \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 agent && mkdir -p /workspace/home /workspace/output /workspace/input \
    && chown -R agent:agent /workspace
COPY desktop.py /opt/desktop.py
COPY file_tool.py /opt/file_tool.py
COPY check_page.py /opt/check_page.py
COPY activity.py /opt/activity.py
COPY command_tool.py /opt/command_tool.py
COPY welcome.html /opt/welcome.html
COPY preview_server.py /opt/preview_server.py
USER 1000:1000
WORKDIR /workspace
EXPOSE 6080 8080
CMD ["python3", "/opt/desktop.py"]
