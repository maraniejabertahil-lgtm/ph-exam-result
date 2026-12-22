FROM apify/actor-node-playwright-firefox:22

ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

COPY package.json ./
RUN npm --quiet set progress=false \
    && npm install --omit=dev --no-audit --no-fund

COPY . ./

CMD ["sh", "-c", "xvfb-run -a -s \"-ac -screen 0 1920x1080x24+32 -nolisten tcp\" node main.js"]
