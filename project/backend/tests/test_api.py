from fastapi.testclient import TestClient

from backend.api import create_app


def _client() -> TestClient:
    return TestClient(create_app())


def test_api_state_step_table_and_cors():
    client = _client()

    res_state = client.get("/api/state", headers={"Origin": "http://127.0.0.1:5500"})
    assert res_state.status_code == 200
    assert res_state.headers.get("access-control-allow-origin") == "*"
    data = res_state.json()
    assert data["current_state"] == "0k"
    assert data["balance"] == 0

    res_step = client.post("/api/step", json={"symbol": "COIN_10K"})
    assert res_step.status_code == 200
    body = res_step.json()
    assert body["step_result"]["next_state"] == "10k"
    assert body["state"]["balance"] == 10000

    res_bad = client.post("/api/step", json={"symbol": "INVALID_SYM"})
    assert res_bad.status_code == 400
    assert client.get("/api/state").json()["balance"] == 10000

    res_table = client.get("/api/table")
    assert res_table.status_code == 200
    tbl = res_table.json()
    assert tbl["current_state"] == "10k"
    assert tbl["initial_state"] == "0k"
    assert len(tbl["rows"]) == len(tbl["states"])


def test_api_run_sequence_dry_run_empty_and_invalid():
    client = _client()
    # Đặt tồn kho COFFEE = 1 (15.000đ) để kiểm tra cạn kho giữa chuỗi
    cfg = client.get("/api/state").json()
    products = [
        {**p, "stock": 1 if p["code"] == "COFFEE" else p["stock"]}
        for p in cfg["products"]
    ]
    assert client.put(
        "/api/config",
        json={
            "max_balance": cfg["max_balance"],
            "denominations": cfg["denominations"],
            "products": products,
        },
    ).status_code == 200

    seq = ["COIN_20K", "COIN_20K", "BUY_COFFEE", "BUY_COFFEE"]
    dry = client.post(
        "/api/run-sequence",
        json={"symbols": seq, "reset_first": True, "dry_run": True},
    )
    assert dry.status_code == 200
    dry_json = dry.json()
    assert dry_json["steps"][2]["output"]["code"] == "DISPENSE"
    assert dry_json["steps"][3]["output"]["code"] == "OUT_OF_STOCK"
    assert dry_json["final_state"] == "20k"
    assert dry_json["all_accepted_operations"] is False

    # Máy thật vẫn giữ nguyên ở 0k và stock=1
    live_state = client.get("/api/state").json()
    assert live_state["current_state"] == "0k"
    assert next(p for p in live_state["products"] if p["code"] == "COFFEE")["stock"] == 1

    # Chuỗi rỗng thành công
    empty = client.post(
        "/api/run-sequence",
        json={"symbols": [], "reset_first": False, "dry_run": False},
    )
    assert empty.status_code == 200
    assert empty.json()["steps"] == []
    assert empty.json()["all_accepted_operations"] is True

    # Nạp 10k rồi gửi chuỗi chứa ký hiệu lỗi -> 400 và không reset hay thay đổi máy
    client.post("/api/step", json={"symbol": "COIN_10K"})
    bad = client.post(
        "/api/run-sequence",
        json={"symbols": ["COIN_20K", "BOGUS"], "reset_first": True, "dry_run": False},
    )
    assert bad.status_code == 400
    assert client.get("/api/state").json()["balance"] == 10000

    bad_dry = client.post(
        "/api/run-sequence",
        json={"symbols": ["COIN_20K", "BOGUS"], "reset_first": True, "dry_run": True},
    )
    assert bad_dry.status_code == 400
    assert client.get("/api/state").json()["balance"] == 10000


def test_api_rejects_boolean_and_float_numeric_fields():
    client = _client()
    assert client.post("/api/restock", json={"code": "COCA", "amount": True}).status_code == 422
    assert client.post("/api/restock", json={"code": "COCA", "amount": 1.5}).status_code == 422
    st = client.get("/api/state").json()
    coca = next(p for p in st["products"] if p["code"] == "COCA")
    assert coca["stock"] == 5

    bad_cfg_products = [
        {**p, "stock": True if p["code"] == "COCA" else p["stock"]}
        for p in st["products"]
    ]
    res = client.put(
        "/api/config",
        json={
            "max_balance": st["max_balance"],
            "denominations": st["denominations"],
            "products": bad_cfg_products,
        },
    )
    assert res.status_code == 422


def test_api_reset_vs_clear_log():
    client = _client()
    client.post("/api/step", json={"symbol": "COIN_20K"})
    client.post("/api/step", json={"symbol": "BUY_AQUAFINA"})  # còn 10k, doanh thu 10k

    cleared = client.post("/api/clear-log")
    assert cleared.status_code == 200
    st_cleared = cleared.json()
    assert st_cleared["log"] == []
    assert st_cleared["balance"] == 10000
    assert next(p for p in st_cleared["products"] if p["code"] == "AQUAFINA")["stock"] == 4

    # Đổi cấu hình max_balance=30000 để kiểm tra session reset giữ cấu hình đã lưu
    client.put(
        "/api/config",
        json={
            "max_balance": 30000,
            "denominations": [10000, 20000],
            "products": [{"code": "AQUAFINA", "name": "Nước suối", "price": 10000, "stock": 2, "enabled": True}],
        },
    )
    client.post("/api/step", json={"symbol": "COIN_10K"})
    reset_session = client.post("/api/reset", json={"factory_reset": False})
    assert reset_session.status_code == 200
    st_sess = reset_session.json()
    assert st_sess["current_state"] == "0k"
    assert st_sess["max_balance"] == 30000
    assert st_sess["products"][0]["stock"] == 2

    reset_factory = client.post("/api/reset", json={"factory_reset": True})
    assert reset_factory.status_code == 200
    st_fac = reset_factory.json()
    assert st_fac["max_balance"] == 50000
    assert [p["code"] for p in st_fac["products"]] == ["AQUAFINA", "COCA", "COFFEE"]


def test_api_config_validation_and_restock():
    client = _client()
    client.post("/api/step", json={"symbol": "COIN_10K"})
    before = client.get("/api/state").json()

    # Tắt toàn bộ sản phẩm -> 400 không đổi trạng thái
    bad_disabled = client.put(
        "/api/config",
        json={
            "max_balance": 50000,
            "denominations": [10000],
            "products": [{**p, "enabled": False} for p in before["products"]],
        },
    )
    assert bad_disabled.status_code == 400
    assert client.get("/api/state").json() == before

    # Hạn mức không hợp lệ
    bad_max = client.put(
        "/api/config",
        json={"max_balance": 15000, "denominations": [10000], "products": before["products"]},
    )
    assert bad_max.status_code == 400
    assert client.get("/api/state").json() == before

    # Cập nhật cấu hình hợp lệ với mệnh giá 50k và AQUAFINA stock=0 -> reset về 0k
    ok_cfg = client.put(
        "/api/config",
        json={
            "max_balance": 50000,
            "denominations": [10000, 20000, 50000],
            "products": [
                {"code": "AQUAFINA", "name": "Nước suối", "price": 10000, "stock": 0, "enabled": True}
            ],
        },
    )
    assert ok_cfg.status_code == 200
    assert ok_cfg.json()["current_state"] == "0k"
    assert ok_cfg.json()["max_balance"] == 50000
    assert ok_cfg.json()["denominations"] == [10000, 20000, 50000]

    # Nạp 10k rồi restock lỗi và restock hợp lệ giữa phiên
    client.post("/api/step", json={"symbol": "COIN_10K"})
    assert client.post("/api/restock", json={"code": "AQUAFINA", "amount": -1}).status_code == 400
    assert client.post("/api/restock", json={"code": "UNKNOWN", "amount": 2}).status_code == 400

    res_ok = client.post("/api/restock", json={"code": "AQUAFINA", "amount": 4})
    assert res_ok.status_code == 200
    assert res_ok.json()["balance"] == 10000
    assert res_ok.json()["products"][0]["stock"] == 4


def test_api_scenarios_list_and_load():
    client = _client()
    # Sửa cấu hình custom trước
    client.put(
        "/api/config",
        json={
            "max_balance": 20000,
            "denominations": [10000],
            "products": [{"code": "AQUAFINA", "name": "Nước", "price": 10000, "stock": 1, "enabled": True}],
        },
    )

    res_list = client.get("/api/scenarios")
    assert res_list.status_code == 200
    scenarios = res_list.json()["scenarios"]
    assert len(scenarios) == 7

    res_load = client.post("/api/scenarios/out_of_stock/load")
    assert res_load.status_code == 200
    loaded = res_load.json()
    assert loaded["state"]["max_balance"] == 50000
    coca = next(p for p in loaded["state"]["products"] if p["code"] == "COCA")
    assert coca["stock"] == 0
    assert loaded["scenario"]["id"] == "out_of_stock"

    res_404 = client.post("/api/scenarios/does_not_exist/load")
    assert res_404.status_code == 404
