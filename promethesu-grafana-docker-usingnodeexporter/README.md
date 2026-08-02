# Prometheus & Grafana : Demo for creating Prometheus, Grafana and node exporter using docker-compose.

To start practicing with **Grafana** and **Prometheus**, you can use **Docker** to create isolated containers for both services. Below is a step-by-step guide to set up a working local monitoring stack using Docker Compose — the easiest and most common approach.

---

## ✅ Goal
Deploy:
- **Prometheus** — for metrics collection and storage
- **Grafana** — for visualization and dashboards
- **node exporter** - To see real system metrics

Both will run in separate Docker containers and communicate internally.

---

## 🛠️ Step-by-Step: Deploy Prometheus + Grafana with Docker Compose

### 1. **Create a Project Directory**
```bash
mkdir prometheus-grafana-demo
cd prometheus-grafana-demo
```

### 2. **Create `docker-compose.yml`**

Create a file named `docker-compose.yml`:

```yaml

version: '3.8'
services:
  prometheus:
    image: prom/prometheus:latest
    container_name: prometheus
    restart: unless-stopped
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.templates=/templates/prometheus.tmpl' # 
      - '--web.listen-address=0.0.0.0:9090'
      - '--web.enable-admin-api'
    networks:
      - monitoring-net
  grafana:
    image: grafana/grafana:latest
    container_name: grafana
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_USER=admin
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana-data:/var/lib/grafana
    networks:
      - monitoring-net
    depends_on:
      - prometheus
  node_exporter:
    image: prom/node-exporter:latest
    container_name: node_exporter
    restart: unless-stopped
    ports:
      - "9100:9100"
    volumes:
      - /proc:/proc:ro
      - /:/rootfs:ro
      - /var/run:/var/run:ro
    command:
      - '--path.procfs=/proc'
      - '--path.rootfs=/rootfs'
      - '--path.sysfs=/sys'
      - '--collector.filesystem.ignored-mount-points=^/(sys|proc|dev|host|etc)($|/)'
    networks:
      - monitoring-net
networks:
  monitoring-net:
    driver: bridge
volumes:
  grafana-data:
```

> ✅ This sets up two services:
> - Prometheus on `http://localhost:9090`
> - Grafana on `http://localhost:3000` (admin/admin login)

### 3. **Create Prometheus Configuration File**

Create `prometheus.yml` in the same directory:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'node_exporter'
    static_configs:
      - targets: ['host.docker.internal:9100']  # For Linux/macOS
```

> ⚠️ **Note on `host.docker.internal`**:  
> This is used to reach services on the **host machine** (like `node_exporter`) from inside the container.  
> If you’re on **Linux**, use `172.17.0.1` (Docker gateway) instead, or skip `node_exporter` for now (see below).

> ✅ **Important**: This config scrapes **Prometheus itself** (self-monitoring). To monitor your machine (CPU, RAM, etc.), you'll need **node_exporter**, which we’ll add next.

---

### 🌟 Optional: Add `node_exporter` to Monitor Host Machine

To see real system metrics (CPU, memory, disk, etc.), add `node_exporter`:

#### ➕ Add to `docker-compose.yml` (under `services`):

```yaml
  node_exporter:
    image: prom/node-exporter:latest
    container_name: node_exporter
    restart: unless-stopped
    ports:
      - "9100:9100"
    volumes:
      - /proc:/proc:ro
      - /:/rootfs:ro
      - /var/run:/var/run:ro
    command:
      - '--path.procfs=/proc'
      - '--path.rootfs=/rootfs'
      - '--path.sysfs=/sys'
      - '--collector.filesystem.ignored-mount-points=^/(sys|proc|dev|host|etc)($|/)'
    networks:
      - monitoring-net
```

> ✅ Now Prometheus will scrape `node_exporter` at `http://node_exporter:9100/metrics`  
> ✅ **Update the `prometheus.yml`** to use the service name:
> ```yaml
>   - job_name: 'node_exporter'
>     static_configs:
>       - targets: ['node_exporter:9100']   # ← Changed from host.docker.internal
> ```

> 💡 **Linux users**: You may need to run `docker-compose` with `sudo`, or [set up Docker without sudo](https://docs.docker.com/engine/install/linux-postinstall/).

---

### 4. **Start the Stack**

From the project directory, run:

```bash
docker-compose up -d
```

This downloads the images and starts all containers in the background.

Wait 10–20 seconds for everything to initialize.

---

### 5. **Access the Services**

#### 🔍 Prometheus UI
Open in browser:
> http://localhost:9090

→ Go to **Status > Targets** — you should see:
- `prometheus` (UP)
- `node_exporter` (UP)

→ Try a test query: `up` — should return 1 for each target.

#### 📊 Grafana UI
Open in browser:
> http://localhost:3000

Login with:
- Username: `admin`
- Password: `admin`

You’ll be prompted to change the password — do so or skip it.

---

### 6. **Add Prometheus as a Data Source in Grafana**

1. Click **Add data source**.
2. Select **Prometheus**.
3. Set **URL** to: `http://prometheus:9090`  
   > (Use the service name, NOT localhost — they’re in the same Docker network!)
4. Click **Save & Test** → Should say “Data source is working”.

---

### 7. **Load a Dashboard (Optional but Recommended)**

1. Click **+ Create → Import**.
2. Enter **Dashboard ID**: `1860` *(Node Exporter Full)*
3. Click **Load**.
4. Select **Prometheus** as the data source.
5. Click **Import**.

Now you’ll see real-time system metrics: CPU usage, memory, disk I/O, etc. 🚀

---

## ✅ Bonus: View Logs & Debug

```bash
# View Prometheus logs
docker logs prometheus

# View Grafana logs
docker logs grafana

# View node_exporter logs
docker logs node_exporter

# Stop everything
docker-compose down
```

---

## 📌 Summary

| Component       | URL                     | Credentials      |
|-----------------|--------------------------|------------------|
| Prometheus      | `http://localhost:9090`  | None             |
| Grafana         | `http://localhost:3000`  | `admin/admin`    |
| Node Exporter   | `http://localhost:9100`  | None (metrics only) |

---

## 🧠 Next Steps to Practice

- Write and test custom Prometheus queries (PromQL)
- Create a custom Grafana dashboard
- Add Alertmanager for alerts
- Monitor a web app (e.g., nginx, Python app exposing `/metrics`)
- Use `docker-compose down` and rebuild to practice cleanup

---

You now have a full, production-like monitoring stack running locally! Enjoy practicing **Prometheus + Grafana** without worrying about infrastructure. 🎉