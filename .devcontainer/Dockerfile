FROM koalaman/shellcheck:v0.12.0@sha256:58f379f5dc85dd049c9795f66706745f7cf9c8638f5149f4a5b87c0d42de4149 AS shellcheck

FROM python:3.13-bookworm@sha256:13fd93ea124518ab0c504b2eabd13e11d22706a958c82c0091b0399f22c2f82f
COPY --from=shellcheck /bin/shellcheck /usr/local/bin/shellcheck

ARG TASK_VERSION=3.55.0
ARG TARGETARCH
RUN case "$TARGETARCH" in \
        amd64) sha=82ed42072d958476ee5da1619366bcc6bff06cc567eb1403e83be3b03a21dd03 ;; \
        arm64) sha=6dadcfe592c04b1ac4cbb3175cf4388a61e01359ce699164a2ddf441a50d36db ;; \
        *) echo "no pinned go-task for '$TARGETARCH'" >&2; exit 1 ;; \
    esac \
 && curl -fsSL -o /tmp/task.tar.gz "https://github.com/go-task/task/releases/download/v${TASK_VERSION}/task_linux_${TARGETARCH}.tar.gz" \
 && echo "$sha  /tmp/task.tar.gz" | sha256sum -c - \
 && tar -xzf /tmp/task.tar.gz -C /usr/local/bin task \
 && rm /tmp/task.tar.gz

# The mounted repository belongs to the host's user, and git refuses to read a repository owned by someone else.
RUN git config --system --add safe.directory '*' \
 && useradd --create-home --uid 1000 --shell /bin/bash dev
USER dev
