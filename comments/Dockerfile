# The Booklight comments service: the auth endpoints, the comments websocket and the client bundle on one port.
# Build from the repository root: docker build -f comments/Dockerfile -t booklight-comments .
# Run with BOOKLIGHT_AUTH_SECRET and BOOKLIGHT_AUTH_ORIGIN set, /data on a volume, and the port published on the host's
# loopback only (e.g. -p 127.0.0.1:4390:4390). Invites: docker exec <container> booklight-auth invite --name "Anna";
# the export: docker exec <container> booklight-comments export > comments.json
FROM node:24.15.0-bookworm-slim AS build
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0
WORKDIR /app/comments
COPY comments/package.json comments/pnpm-lock.yaml ./
RUN corepack pnpm install --frozen-lockfile
COPY comments/client ./client
RUN corepack pnpm run build:client && rm -rf node_modules && corepack pnpm install --frozen-lockfile --prod

FROM node:24.15.0-bookworm-slim
WORKDIR /app
COPY auth/src /app/auth/src
COPY auth/bin /app/auth/bin
COPY comments/src /app/comments/src
COPY comments/bin /app/comments/bin
COPY comments/package.json /app/comments/
COPY --from=build /app/comments/node_modules /app/comments/node_modules
COPY --from=build /app/comments/dist /app/comments/dist
RUN ln -s /app/auth/bin/booklight-auth /usr/local/bin/booklight-auth \
 && ln -s /app/comments/bin/booklight-comments /usr/local/bin/booklight-comments \
 && mkdir -p /data && chown node:node /data
USER node
VOLUME /data
ENV BOOKLIGHT_AUTH_DB=/data/auth.db BOOKLIGHT_COMMENTS_DB=/data/comments.db BOOKLIGHT_AUTH_LISTEN=0.0.0.0:4390
# Mount the book's dist read-only and set BOOKLIGHT_COMMENTS_ANCHORS=<mount>/comment-anchors.json, so each start
# re-anchors threads to the deployed build (docs/comments-changing-pages.md); restart after every deploy of the book.
EXPOSE 4390
CMD ["node", "/app/comments/src/main.ts"]
