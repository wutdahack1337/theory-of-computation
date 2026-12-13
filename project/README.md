# Máy Bán Hàng Tự Động — Mealy Machine (CT121)

Web app mô phỏng **Máy bán hàng tự động** bằng mô hình **Mealy Machine** $M = (Q, \Sigma, \Omega, \delta, \lambda, q_0)$ với kiến trúc **tách biệt hoàn toàn Backend và Frontend**.

## 1. Cấu trúc thư mục

```text
project/
├── pytest.ini                  # Cấu hình chạy pytest cho backend
├── backend/
│   ├── mealy.py                # Lõi MealyMachine thuần Python (Q, Sigma, Omega, delta, lambda, q0)
│   ├── vending.py              # Domain máy bán hàng, cấu hình, 7 kịch bản mẫu, sinh động delta/lambda
│   ├── api.py                  # FastAPI REST API + CORS
│   └── tests/                  # Unit tests, integration tests và property/invariant tests
└── frontend/
    ├── index.html              # Giao diện 6 tab + panel đồ thị trạng thái gắn kèm
    ├── styles.css              # CSS thuần không framework
    ├── api.js                  # Gọi REST API từ backend qua fetch()
    ├── graph.js                # Render đồ thị trạng thái SVG thuần
    ├── app.js                  # Bộ điều khiển logic cho các tab và đồ thị đồng bộ
    └── tests/                  # Unit tests JS bằng Node (node --test)
```

## 2. Cách chạy ứng dụng (2 tiến trình tách biệt)

### Terminal 1 — Chạy Backend (FastAPI, cổng `8000`)

```powershell
cd project
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000 --reload
```

- Tài liệu API tự động (Swagger): `http://127.0.0.1:8000/docs`

### Terminal 2 — Chạy Frontend (Static Web, cổng `5500`)

```powershell
cd project\frontend
python -m http.server 5500
```

- Mở trình duyệt tại: `http://127.0.0.1:5500`

## 3. Chạy kiểm thử tự động

Chạy từ thư mục `project/`:

```powershell
# Kiểm thử backend (unit, API integration, property & invariant fuzz tests)
python -m pytest -v

# Kiểm thử các hàm xử lý frontend (graph geometry, edge filter, helpers, XSS check)
node --test frontend/tests/*.mjs
```
