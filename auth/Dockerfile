# The Booklight auth service. Build from the repository root: docker build -f auth/Dockerfile -t booklight-auth .
# Run with BOOKLIGHT_AUTH_SECRET and BOOKLIGHT_AUTH_ORIGIN set, /data on a volume, and the port published on the host's
# loopback only (e.g. -p 127.0.0.1:4390:4390). Invites: docker exec <container> booklight-auth invite --name "Anna"
FROM node:24.15.0-bookworm-slim
WORKDIR /app
COPY auth/src /app/src
COPY auth/bin /app/bin
RUN ln -s /app/bin/booklight-auth /usr/local/bin/booklight-auth && mkdir -p /data && chown node:node /data
USER node
VOLUME /data
ENV BOOKLIGHT_AUTH_DB=/data/auth.db BOOKLIGHT_AUTH_LISTEN=0.0.0.0:4390
EXPOSE 4390
CMD ["node", "/app/src/main.ts"]
