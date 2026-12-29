# 部署与运维指南

## 1. 本地开发

### 后端

```bash
pip install -r backend/requirements.txt
PYTHONPATH=. uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

首次启动会初始化 `data/app.db` 并自动导入 `data/policies/` 下的预置模板文档。

首次打开前端会进入“初始化企业管理员”页面（无默认账号密码）；也可在启动前设置环境变量 `ADMIN_USERNAME`、`ADMIN_PASSWORD` 预设管理员。

### 前端

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`，Vite 将 `/api` 代理至 `http://127.0.0.1:8000`。

---

## 2. Docker Compose 部署（单机推荐）

```bash
cp .env.example .env
# 生产环境请修改 AUTH_SECRET 与 ORGANIZATION_NAME
# 可留空 ADMIN_PASSWORD，首次打开前端完成管理员初始化；也可在 .env 预设
# ADMIN_USERNAME=admin
# ADMIN_PASSWORD=StrongPassword1
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps
docker compose -f deploy/docker-compose.yml logs -f backend
```

访问：

- 前端：`http://<服务器IP>:8080`
- 后端 API 文档：`http://<服务器IP>:8000/docs`

服务说明：

| 服务 | 镜像来源 | 端口 | 说明 |
|---|---|---:|---|
| backend | `backend/Dockerfile` (python:3.11-slim) | 8000 | FastAPI + SQLite，数据挂载命名卷 `energy_data` |
| frontend | `frontend/Dockerfile` (node:20 + nginx:1.27) | 8080→80 | Vue 3 静态资源 + `/api` 反向代理 |

更新代码后重新构建：

```bash
docker compose -f deploy/docker-compose.yml up -d --build
```

备份数据卷（SQLite 数据库）：

```bash
docker run --rm -v energy-compliance-rag_energy_data:/data -v $(pwd):/backup alpine \
  tar czf /backup/energy-data-$(date +%F).tar.gz -C /data .
```

---

## 3. Kubernetes 部署

修改 `deploy/k8s/backend.yaml` 与 `frontend.yaml` 中的镜像地址（`ghcr.io/your-org/...`）与 `Secret` 中的密钥后执行：

```bash
kubectl apply -f deploy/k8s/namespace.yaml
kubectl apply -f deploy/k8s/backend.yaml
kubectl apply -f deploy/k8s/frontend.yaml
kubectl apply -f deploy/k8s/ingress.yaml

kubectl -n energy-compliance-rag get pods,svc,ingress
kubectl -n energy-compliance-rag logs deploy/energy-rag-backend --tail=100
```

说明：

- 后端 Deployment 为 2 副本，配置 readiness/liveness 探针与滚动更新策略（`maxUnavailable: 0`）；
- 数据持久化使用 PVC `energy-rag-data`（默认 5Gi）；
- 生产建议将 SQLite 替换为 PostgreSQL（外部托管或集群内 StatefulSet），避免多副本写 SQLite 冲突；当前 2 副本主要用于验证滚动发布与无状态 API；
- 登录安全：密码策略为至少 8 位且包含字母和数字；连续 5 次登录失败锁定该用户名 5 分钟；
- 账号与权限：支持 admin（系统管理 + 知识库）/ editor（知识库维护）/ viewer（只读问答）；可在“用户与权限”中新增、停用、重置密码、调整角色。
- Ingress 示例域名为 `energy-rag.example.com`，实际部署请替换并配置 TLS。

---

## 4. 内网 / 离线交付

### 4.1 导出与导入镜像

联网构建机：

```bash
docker build -f backend/Dockerfile -t energy-rag-backend:1.0.0 .
docker build -f frontend/Dockerfile -t energy-rag-frontend:1.0.0 .
docker save energy-rag-backend:1.0.0 energy-rag-frontend:1.0.0 -o energy-rag-images.tar
```

内网服务器：

```bash
docker load -i energy-rag-images.tar
# 将 deploy/docker-compose.yml 中 build 改为 image 引用后启动
docker compose -f deploy/docker-compose.yml up -d
```

### 4.2 离线模型

- 方案 A：内网部署 vLLM / Ollama，提供 OpenAI 兼容接口，配置 `LLM_BASE_URL`、`LLM_MODEL`；
- 方案 B：不接模型，保持默认抽取式回答模式，满足“可溯源、可用、零外网依赖”；
- 无论是否接入模型，数据（知识库、问答日志、评测结果）都保存在本地卷内，不出内网。

### 4.3 启用 HTTPS（Nginx 示例）

```nginx
server {
    listen 443 ssl;
    server_name energy-rag.example.com;
    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    location /api/ { proxy_pass http://127.0.0.1:8000; }
    location / { root /usr/share/nginx/html; try_files $uri $uri/ /index.html; }
}
```

---

## 5. 资料更新与发布流程

1. 将新的 Markdown / TXT（或先人工转成文本）放入 `data/policies/`，保证 frontmatter 中的 `doc_id`、`version`、`effective_date`、`expiry_date`、`status` 正确；
2. 执行 `PYTHONPATH=. python scripts/ingest.py`，或使用前端“知识库管理 → 新增文档”；
3. 同 `doc_id` 发布新版本时，旧版本设置 `expiry_date` 与 `status: abolished`，新版本设置新的生效日期；
4. 运行 `PYTHONPATH=. python scripts/evaluate.py`，确认核心指标未回退；
5. 重启后端或等待索引生效（当前条款检索实时读取 SQLite，无需额外构建索引）。

---

## 6. 日志与排障

- 后端日志：`uvicorn` 标准输出 / `docker compose logs backend` / `kubectl logs`；
- 业务审计：前端“系统设置 → 接口与鉴权”或 `GET /api/qa/logs` 查看每次问答 trace_id、模式、分数、耗时；
- 常见问题：
  - `401`：Token 过期或 `AUTH_SECRET` 被修改，需要重新登录；
  - 一直拒答：检查文档是否已入库、`effective_date` 是否晚于当前日期、`expiry_date` 是否已过期，或适当调低 `REFUSAL_THRESHOLD`（需重跑评测确认）；
  - 无法连接后端：检查前端 Nginx `/api` 代理、docker compose 网络、后端 8000 端口健康检查。
