FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build

EXPOSE 5173
# Serve the production build; vite preview honors COLE_API_TARGET via runtime proxy
# is not used in preview, so we serve static build and let the browser call /api
# through the same origin. For the compose demo we run the dev server which proxies.
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
