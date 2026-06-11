FROM node:20

WORKDIR /app

ARG BUILD_ID=dev
ARG NEXT_PUBLIC_API_URL=/api

ENV BUILD_ID=${BUILD_ID}
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}

COPY package.json package-lock.json* ./

RUN npm install

COPY . .

RUN npm run build

EXPOSE 3000

CMD ["npm", "start"]
