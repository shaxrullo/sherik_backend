# 🚀 Locust Load Test - Sherik Backend

## Maqsadi

Sherik Backend'ning 5 ta asosiy API endpoint'ini **50 foydalanuvchi** orqali load testing orqali performance va stability tekshirish.

## Ishlamalarni Tekshiradigan Endpoint'lar

| # | Endpoint | Method | Vazifasi |
|---|----------|--------|----------|
| 1 | `/api/v1/auth/register/` | POST | Foydalanuvchi ro'yxatdan o'tish |
| 2 | `/api/v1/auth/login/` | POST | Tizimga kirish |
| 3 | `/api/v1/listings/` | GET | E'lonlar ro'yxatini ko'rish |
| 4 | `/api/v1/listings/` | POST | Yangi e'lon yaratish |
| 5 | `/api/v1/listings/{id}/` | GET | E'lonning tafsilotlarini ko'rish |
| 6 | `/api/v1/favorites/add/` | POST | E'lonni sevimligga qo'shish |
| 7 | `/api/v1/favorites/` | GET | Sevimli e'lonlarni ko'rish |

## O'rnatish

### 1. Locust o'rnatish

```bash
pip install locust
```

### 2. Backend'ni local'da ishga tushirish

```bash
# Terminal 1: Backend server
cd /path/to/backend_sherik
python manage.py runserver 0.0.0.0:8000
```

## Ishga Tushirish

### Option 1: Web UI orqali (Interactive)

```bash
locust -f load_test/locustfile.py --host=http://localhost:8000 --web
```

Keyin **http://localhost:8089** saytiga kiring va:
- **Number of users (peak concurrency)**: 50
- **Spawn rate (users spawned/sec)**: 1
- **Run time**: 5m (5 minut)
- Tugmani bosing: **Start Swarming**

### Option 2: Headless mode (Automated, natijalari print)

```bash
# 50 user, 1 user/sec ramp-up, 5 minut test
locust -f load_test/locustfile.py \
  --host=http://localhost:8000 \
  -u 50 \
  -r 1 \
  -t 5m \
  --headless \
  --csv=results
```

**Natijalari:** `results_stats.csv` va `results_stats_history.csv` yaratiladi.

### Option 3: Short test (tez tekshirish)

```bash
locust -f load_test/locustfile.py \
  --host=http://localhost:8000 \
  -u 10 \
  -r 2 \
  -t 1m \
  --headless
```

## Performance Kutilgan Natijalar

### ✅ YAXSHI (Green Zone)

| Metrika | Expected | Status |
|---------|----------|--------|
| **Avg Response Time** | 50-200ms | ✅ |
| **P95 Response Time** | <500ms | ✅ |
| **P99 Response Time** | <1000ms | ✅ |
| **Throughput** | 10-20 req/sec | ✅ |
| **Success Rate** | >95% | ✅ |
| **Error Rate** | <5% | ✅ |
| **CPU Usage** | <70% | ✅ |
| **Memory Usage** | <80% | ✅ |

### ⚠️ OGOHLANTIRISH (Yellow Zone)

| Metrika | Ogohlantirish | Tadbir |
|---------|--------------|--------|
| **Avg Response Time** | 200-500ms | Optimize slow queries |
| **Success Rate** | 90-95% | Increase timeout, check errors |
| **Error Rate** | 5-10% | Debug failing endpoints |

### ❌ XATOLI (Red Zone)

| Metrika | Xatoli | Tadbir |
|---------|--------|--------|
| **Avg Response Time** | >500ms | Optimize database, caching |
| **Success Rate** | <90% | Critical issues, don't deploy |
| **Error Rate** | >10% | Fix bugs before deployment |
| **Crash/Timeout** | Frequent | Infrastructure upgrade needed |

## Load Test Konfiguratsiyasi

### `locustfile.py` Settings

```python
# Foydalanuvchi kutish vaqti (randomized)
wait_time = between(1, 3)  # 1-3 soniya

# Task weights (ishning foizlari)
@task(1)  → 10% - GET /listings/
@task(2)  → 20% - POST /listings/ (yangi e'lon)
@task(3)  → 30% - GET /listings/{id}/ (tafsilotlar)
@task(1)  → 10% - POST /favorites/add/
@task(1)  → 10% - GET /favorites/

# Remaining 20% - Login/Register
```

## Natijalari Tahlil Qilish

### 1. Web UI Metrikalari

**Locust Web Interface'da:**
- **Statistics** tab → Response times va success rates
- **Charts** tab → Real-time graphs
- **Failures** tab → Failed so'rovlar va xatolar

### 2. CSV Reports

```bash
# results_stats.csv - Endpoint statistikasi
Type,Name,# requests,# failures,Median,Average,Min,Max,Content-Type

# results_stats_history.csv - Time-series data
Time,Type,Name,# requests,# failures,Median,Average,Min,Max,Content-Type
```

### 3. Console Output

```
Test Results:
================================
✅ Total requests: 5000
✅ Successful: 4850 (97%)
❌ Failed: 150 (3%)

Endpoint Statistics:
  POST /api/v1/auth/register/: 500 req, avg 120ms, 98% success
  GET /api/v1/listings/: 1500 req, avg 85ms, 97% success
  POST /api/v1/listings/: 1000 req, avg 150ms, 95% success
  GET /api/v1/listings/{id}/: 1500 req, avg 90ms, 98% success
  POST /api/v1/favorites/add/: 500 req, avg 110ms, 96% success

Average Response Time: 112ms
Success Rate: 97%
```

## Troubleshooting

### Xato 1: "Connection refused"
```bash
# Backend server ishlamayaptimi tekshirish
curl http://localhost:8000/health/
```

### Xato 2: "timeout"
```bash
# Backend log'larida xatolar ko'rish
# Backend server'ini qayta ishga tushirish
python manage.py runserver 0.0.0.0:8000
```

### Xato 3: "Max retries exceeded"
```bash
# Database'ni tekshirish
python manage.py dbshell
# Yoki Django shells'da tekshirish
python manage.py shell
>>> from users.models import User
>>> User.objects.count()
```

## Best Practices

1. **Incrementally increase users**
   - Start: 10 users
   - Then: 25, 50, 100 users
   - Find breaking point

2. **Run multiple times**
   - Morning (less traffic)
   - Evening (more traffic)
   - Different scenarios

3. **Analyze results**
   - Identify slow endpoints
   - Check database queries
   - Look for memory leaks

4. **Document findings**
   - Save CSV results
   - Screenshot metrics
   - Track improvements

5. **Optimize and repeat**
   - Fix issues
   - Re-run tests
   - Compare results

## CI/CD Integration

### GitHub Actions'da run qilish

```yaml
# .github/workflows/load-test.yml
name: Load Test
on: [push]
jobs:
  load-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
      - run: pip install -r requirements.txt locust
      - run: python manage.py migrate
      - run: |
          locust -f load_test/locustfile.py \
            --host=http://localhost:8000 \
            -u 50 -r 1 -t 5m --headless
```

## Qo'shimcha Resurslar

- [Locust Docs](https://docs.locust.io)
- [Performance Testing Best Practices](https://en.wikipedia.org/wiki/Software_performance_testing)
- [Django Performance Optimization](https://docs.djangoproject.com/en/5.1/topics/db/optimization/)

---

**Last Updated:** November 22, 2026  
**Status:** ✅ Ready for MVP Load Testing
