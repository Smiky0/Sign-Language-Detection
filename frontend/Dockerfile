# Step 1: Build the application
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .

ARG VITE_BACKEND_WS_URL
ARG VITE_GEMINI_API_KEY
ARG VITE_GEMINI_MODEL
ARG VITE_GEMINI_PROMPT
ENV VITE_BACKEND_WS_URL=${VITE_BACKEND_WS_URL} \
    VITE_GEMINI_API_KEY=${VITE_GEMINI_API_KEY} \
    VITE_GEMINI_MODEL=${VITE_GEMINI_MODEL} \
    VITE_GEMINI_PROMPT=${VITE_GEMINI_PROMPT}

RUN npm run build

# Step 2: Serve the static build
FROM node:22-alpine

RUN npm install -g serve

WORKDIR /app
COPY --from=build /app/dist /app/dist

EXPOSE 5173

CMD ["serve", "-s", "dist", "-l", "5173"]
