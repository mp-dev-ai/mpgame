# 搜打撤灰盒地图 · 云端部署镜像（Fly.io / Railway / Render 通用）
# 一个 Node 进程同时干两件事：静态文件服务 + WebSocket 联机服务端
FROM node:18-alpine

# 工作目录
WORKDIR /app

# 生产模式（不装 devDependencies；console 日志保持可读）
ENV NODE_ENV=production
# 云平台会覆盖这个值；本地直接 docker run 时默认 8080
ENV PORT=8080

# 先只拷依赖清单，利用镜像层缓存：代码改动不会导致重装依赖
COPY package.json package-lock.json* ./
RUN npm install --omit=dev --no-audit --no-fund

# 再拷业务代码（index.html / server.js / assets / map.obj 等）
COPY . .

# 与代码里的默认端口保持一致
EXPOSE 8080

# 健康检查：server.js 里已实现 GET /health
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "require('http').get({host:'127.0.0.1',port:process.env.PORT||8080,path:'/health'},r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"

CMD ["node", "server.js"]