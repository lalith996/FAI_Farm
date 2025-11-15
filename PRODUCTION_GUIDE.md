# 🏭 FAI-Farm Production Deployment Guide

## Overview

FAI-Farm v2.0 is a production-grade, enterprise-ready hierarchical multi-agent farming simulation system with world-class infrastructure, monitoring, and scalability.

## 🚀 What's New in v2.0

### Core Infrastructure

✅ **Production Configuration Management**
- Environment-based configs (dev, staging, production)
- YAML/JSON configuration support
- Secret management via environment variables
- Hot-reload capability
- Configuration validation

✅ **Structured Logging & Observability**
- JSON structured logging
- Log rotation and archiving
- Performance tracking
- Request tracing
- Audit trails
- Integration with ELK stack

✅ **Database Persistence**
- PostgreSQL with SQLAlchemy ORM
- Async support with asyncpg
- Connection pooling
- Automatic migrations (Alembic)
- Read replicas support
- Query optimization

✅ **Caching Layer**
- Redis integration
- Distributed caching
- Cache invalidation strategies
- Session management

✅ **Error Handling & Resilience**
- Retry mechanisms with exponential backoff
- Circuit breaker pattern
- Rate limiting
- Timeout handling
- Graceful degradation
- Error tracking and alerting

✅ **Monitoring & Metrics**
- Prometheus metrics integration
- Business metrics tracking
- System metrics (CPU, memory, threads)
- Performance metrics
- Custom dashboards (Grafana)
- Alerting

✅ **Security**
- JWT authentication
- Password hashing (bcrypt)
- CORS configuration
- Rate limiting
- SQL injection prevention
- Input validation

### DevOps & Infrastructure

✅ **Containerization**
- Multi-stage Docker builds
- Docker Compose orchestration
- Health checks
- Non-root user
- Optimized image size

✅ **CI/CD Pipeline**
- GitHub Actions workflows
- Automated testing (unit, integration, performance)
- Code quality checks (Black, Flake8, Pylint, MyPy)
- Security scanning (Bandit, Trivy, Safety)
- Automated deployments
- Release management

✅ **Monitoring Stack**
- Prometheus for metrics
- Grafana for dashboards
- PgAdmin for database management
- Nginx reverse proxy
- SSL/TLS support

## 📦 Quick Start (Production)

### Prerequisites

- Docker & Docker Compose
- 8GB+ RAM
- 20GB+ disk space
- PostgreSQL 15+
- Redis 7+

### 1. Clone & Configure

```bash
git clone https://github.com/yourorg/FAI_Farm.git
cd FAI_Farm

# Copy environment template
cp .env.example .env

# Edit with your production values
nano .env
```

### 2. Set Environment Variables

```bash
# Required environment variables
export DB_PASSWORD="your-secure-password"
export REDIS_PASSWORD="your-redis-password"
export JWT_SECRET="your-jwt-secret-key"
export ENVIRONMENT="production"
```

### 3. Launch with Docker Compose

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f fai-farm
```

### 4. Access Services

- **API**: http://localhost:8000
- **Dashboard**: http://localhost:8501
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000
- **PgAdmin**: http://localhost:5050

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     Load Balancer (Nginx)                │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │   API Server  │  │  Streamlit   │  │  Prometheus  │  │
│  │  (FastAPI)    │  │  Dashboard   │  │   Metrics    │  │
│  └──────┬───────┘  └──────────────┘  └──────────────┘  │
│         │                                                 │
│  ┌──────▼───────────────────────────────────────┐       │
│  │         Application Layer                     │       │
│  │  - Master Agent (KB, Reasoning, Planning)     │       │
│  │  - Worker Agents (6 types)                    │       │
│  │  - Orchestration (Message Bus, Blackboard)    │       │
│  └──────┬───────────────────────────────────────┘       │
│         │                                                 │
│  ┌──────▼─────┐  ┌──────────┐  ┌─────────────┐         │
│  │ PostgreSQL │  │  Redis   │  │   Grafana   │         │
│  │  Database  │  │  Cache   │  │  Dashboards │         │
│  └────────────┘  └──────────┘  └─────────────┘         │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

## 📊 Monitoring

### Prometheus Metrics

Access metrics at `http://localhost:9090/metrics`

Key metrics:
- `fai_farm_simulations_total` - Total simulations run
- `fai_farm_tasks_completed_total` - Tasks completed by type
- `fai_farm_simulation_duration_seconds` - Simulation duration
- `fai_farm_http_requests_total` - HTTP request count
- `fai_farm_cpu_usage_percent` - CPU usage
- `fai_farm_memory_usage_bytes` - Memory usage

### Grafana Dashboards

Access Grafana at `http://localhost:3000` (default: admin/admin)

Pre-configured dashboards:
1. **System Overview** - CPU, memory, disk, network
2. **Application Metrics** - Simulations, tasks, agents
3. **API Performance** - Request rates, latencies, errors
4. **Business Metrics** - Harvests, efficiency, KPIs

### Logging

Logs are stored in `/logs` directory:
- `FAI-Farm.log` - Application logs
- `FAI-Farm-error.log` - Error logs only
- `FAI-Farm-performance.log` - Performance traces
- `audit.log` - Audit trail

View logs:
```bash
# Real-time logs
docker-compose logs -f fai-farm

# Error logs only
tail -f logs/FAI-Farm-error.log

# Audit trail
tail -f logs/audit.log
```

## 🔒 Security

### Authentication

API uses JWT tokens:

```bash
# Get access token
curl -X POST http://localhost:8000/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password"}'

# Use token in requests
curl -H "Authorization: Bearer <token>" \
  http://localhost:8000/api/simulations
```

### HTTPS/SSL

Configure SSL in `nginx/ssl/`:

```bash
# Generate self-signed cert (development)
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/ssl/key.pem -out nginx/ssl/cert.pem

# Production: Use Let's Encrypt
certbot certonly --webroot -w /var/www/html \
  -d faifarm.com
```

### Rate Limiting

Configured in `config/production.yaml`:

```yaml
security:
  enable_rate_limiting: true
  rate_limit_per_minute: 60
```

## 📈 Scaling

### Horizontal Scaling

```bash
# Scale API servers
docker-compose up -d --scale fai-farm=3

# Update nginx upstream configuration
# nginx/nginx.conf
upstream fai_farm {
    server fai-farm:8000;
    server fai-farm-2:8000;
    server fai-farm-3:8000;
}
```

### Database Scaling

```yaml
# Read replicas in docker-compose.yml
postgres-replica:
  image: postgres:15-alpine
  environment:
    POSTGRES_MASTER_SERVICE_HOST: postgres
    POSTGRES_PASSWORD: ${DB_PASSWORD}
```

### Caching Strategy

```python
# Configure Redis caching
from core.cache import cache_manager

# Cache simulation results
@cache_manager.cached(ttl=300)
def get_simulation_results(sim_id):
    return db.query(Simulation).get(sim_id)
```

## 🧪 Testing

### Run Full Test Suite

```bash
# Unit tests
pytest tests/ -v --cov=.

# Integration tests
pytest tests/integration/ -v

# Performance tests
pytest tests/benchmarks/ --benchmark-only

# Load tests
locust -f tests/load/locustfile.py --headless \
  -u 100 -r 10 -t 5m
```

### CI/CD Pipeline

The CI/CD pipeline runs automatically on:
- Push to main/develop
- Pull requests
- Release tags

Stages:
1. Code Quality (Black, Flake8, Pylint, MyPy)
2. Security Scan (Bandit, Safety, Trivy)
3. Unit Tests (all platforms)
4. Integration Tests
5. Performance Tests
6. Build Docker Image
7. Deploy to Staging
8. Deploy to Production (on release)

## 🔧 Configuration

### Environment Variables

```bash
# Application
ENVIRONMENT=production
DEBUG=false
APP_NAME=FAI-Farm
VERSION=2.0.0

# Database
DB_HOST=postgres
DB_PORT=5432
DB_NAME=fai_farm
DB_USER=farm_user
DB_PASSWORD=your-secure-password

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=your-redis-password

# Security
JWT_SECRET=your-jwt-secret-key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Monitoring
PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus
ENABLE_METRICS=true
METRICS_PORT=9090

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

### Configuration Files

- `config/production.yaml` - Production config
- `config/staging.yaml` - Staging config
- `config/development.yaml` - Development config

## 📚 API Documentation

Interactive API docs available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Key Endpoints

```
POST   /auth/token                 - Get JWT token
GET    /health                     - Health check
GET    /metrics                    - Prometheus metrics

POST   /api/simulations           - Create simulation
GET    /api/simulations/{id}       - Get simulation
GET    /api/simulations/{id}/metrics - Get metrics
POST   /api/simulations/{id}/stop   - Stop simulation

GET    /api/agents                - List agents
GET    /api/agents/{id}            - Get agent status
```

## 🚨 Troubleshooting

### Common Issues

**Issue**: Database connection refused
```bash
# Check PostgreSQL status
docker-compose ps postgres

# View logs
docker-compose logs postgres

# Restart service
docker-compose restart postgres
```

**Issue**: High memory usage
```bash
# Check memory usage
docker stats

# Increase limits in docker-compose.yml
services:
  fai-farm:
    deploy:
      resources:
        limits:
          memory: 4G
```

**Issue**: Slow performance
```bash
# Check metrics
curl http://localhost:9090/metrics | grep duration

# Enable query logging
export LOG_LEVEL=DEBUG
docker-compose restart fai-farm

# Analyze slow queries
docker-compose exec postgres pg_stat_statements
```

## 🔄 Backup & Recovery

### Database Backup

```bash
# Backup
docker-compose exec postgres pg_dump -U farm_user fai_farm > backup.sql

# Restore
docker-compose exec -T postgres psql -U farm_user fai_farm < backup.sql

# Automated backups (cron)
0 2 * * * docker-compose exec postgres pg_dump -U farm_user fai_farm | \
  gzip > /backups/fai_farm_$(date +\%Y\%m\%d).sql.gz
```

### Volume Backup

```bash
# Backup volumes
docker run --rm \
  -v fai_farm_postgres_data:/data \
  -v $(pwd)/backups:/backup \
  ubuntu tar czf /backup/postgres_data.tar.gz /data
```

## 📞 Support

- **Documentation**: https://docs.faifarm.com
- **Issues**: https://github.com/yourorg/FAI_Farm/issues
- **Slack**: https://faifarm.slack.com
- **Email**: support@faifarm.com

## 📄 License

Enterprise License - See LICENSE file for details.

---

**Production Checklist**:
- [ ] Environment variables configured
- [ ] Database initialized and migrated
- [ ] SSL certificates installed
- [ ] Monitoring dashboards configured
- [ ] Backup schedule established
- [ ] Load testing completed
- [ ] Security audit passed
- [ ] Documentation reviewed
- [ ] Team trained on operations
- [ ] Runbooks prepared

🎉 **Ready for Production!**
