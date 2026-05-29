FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json ./
RUN npm install --frozen-lockfile

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ENV NEXT_TELEMETRY_DISABLED 1
RUN npm run build

FROM node:20-alpine
WORKDIR /app
COPY package.json ./
RUN npm install --legacy-peer-deps
RUN ls node_modules/.bin/next || echo "NEXT NOT FOUND"
COPY . .
EXPOSE 3000
CMD ["node_modules/.bin/next", "dev", "-H", "0.0.0.0"]
