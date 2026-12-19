# 每会话沙箱镜像：Agent 的 shell/文件工具在基于它的 Docker 容器里运行。
# 构建：docker build -t workbench-sandbox:local ./sandbox（compose 里的 sandbox 服务会自动构建）
FROM python:3.13.18-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MPLBACKEND=Agg \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8

# 系统工具与中文字体：node 跑 JS/前端脚本，rg 搜索，git 版本管理，fonts-noto-cjk 让 matplotlib/PDF 能显示中文
# 不装 apt 的 npm：它会拖进上百个 node-* 包，构建慢很多；需要 npm 时可在容器里用 node 自带方式或按需装
# 国内网络直连 deb.debian.org 容易超时/502，默认换清华镜像源（可用 --build-arg APT_MIRROR=deb.debian.org 改回）
ARG APT_MIRROR=mirrors.tuna.tsinghua.edu.cn
RUN sed -i "s|deb.debian.org|${APT_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get -o Acquire::Retries=5 install -y --no-install-recommends \
        ca-certificates \
        curl \
        fonts-noto-cjk \
        git \
        nodejs \
        ripgrep \
    && rm -rf /var/lib/apt/lists/*

# 预装 Python 数据分析/文档处理常用库（docs/design.md B4），沙箱默认禁网时也能直接干活
# 国内直连 PyPI 下载大 wheel 很慢，默认走腾讯云镜像（可用 --build-arg PIP_INDEX_URL=... 改回官方源）
ARG PIP_INDEX_URL=https://mirrors.cloud.tencent.com/pypi/simple
RUN pip install --no-cache-dir --timeout 60 --retries 3 -i "${PIP_INDEX_URL}" \
        beautifulsoup4 \
        lxml \
        matplotlib \
        openpyxl \
        pandas \
        pypdf \
        python-docx \
        requests

# 非 root 用户运行；uid/gid 固定为 1000，后端据此给工作区目录授权
RUN useradd --create-home --uid 1000 --shell /bin/bash sandbox \
    && mkdir -p /workspace \
    && chown sandbox:sandbox /workspace

USER sandbox
WORKDIR /workspace
