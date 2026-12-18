FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM python:3.13.18-slim

COPY --from=uv /uv /bin/uv

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

# docker CLI：backend 通过挂载的 /var/run/docker.sock 创建/管理每会话沙箱容器
# 国内网络直连 deb.debian.org 容易超时/502，默认换清华镜像源（可用 --build-arg APT_MIRROR=deb.debian.org 改回）
ARG APT_MIRROR=mirrors.tuna.tsinghua.edu.cn
RUN sed -i "s|deb.debian.org|${APT_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get -o Acquire::Retries=5 install -y --no-install-recommends docker-cli \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先只拷依赖清单，利用镜像层缓存
COPY pyproject.toml uv.lock ./
# 国内网络直连 files.pythonhosted.org 很慢，默认走清华镜像（可用 --build-arg UV_INDEX_URL=https://pypi.org/simple 改回）。
# 先按 uv.lock 导出精确版本 + 哈希，再从索引安装：版本仍由锁文件锁定，但下载走配置的镜像源。
ARG UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV UV_DEFAULT_INDEX=${UV_INDEX_URL}
RUN uv export --frozen --no-dev -o /tmp/requirements.txt \
    && uv venv /app/.venv \
    && uv pip install --python /app/.venv/bin/python -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
