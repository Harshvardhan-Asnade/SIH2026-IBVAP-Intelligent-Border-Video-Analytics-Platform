import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_camera_success(client: AsyncClient):
    payload = {
        "name": "BOP Alpha Gate 1",
        "rtsp_url": "rtsp://192.168.1.100:554/stream1",
        "location_lat": 26.8467,
        "location_lng": 80.9462,
        "location_description": "Main gate, north-facing",
        "camera_type": "FIXED",
    }
    response = await client.post("/api/v1/cameras", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "BOP Alpha Gate 1"
    assert data["status"] == "INACTIVE"
    assert data["active"] is True
    assert data["location_lat"] == 26.8467
    assert data["location_lng"] == 80.9462
    assert "id" in data
    assert "created_at" in data
    assert "updated_at" in data


@pytest.mark.asyncio
async def test_create_camera_validation_failure(client: AsyncClient):
    # Empty name
    res = await client.post(
        "/api/v1/cameras",
        json={"name": "   ", "rtsp_url": "rtsp://192.168.1.100:554/stream"},
    )
    assert res.status_code == 422
    data = res.json()
    assert "error" in data
    assert data["error"]["code"] == "VALIDATION_ERROR"

    # Invalid RTSP URL (HTTP instead of RTSP)
    res2 = await client.post(
        "/api/v1/cameras",
        json={"name": "Gate 2", "rtsp_url": "http://192.168.1.100/stream"},
    )
    assert res2.status_code == 422
    data2 = res2.json()
    assert "error" in data2
    assert data2["error"]["code"] == "VALIDATION_ERROR"

    # Invalid latitude
    res3 = await client.post(
        "/api/v1/cameras",
        json={"name": "Gate 3", "rtsp_url": "rtsp://192.168.1.100:554/stream", "location_lat": 95.0},
    )
    assert res3.status_code == 422


@pytest.mark.asyncio
async def test_rtsp_credential_redaction(client: AsyncClient):
    secret_pass = "SuperSecretPassword123!"
    payload = {
        "name": "Secure Border Post 4",
        "rtsp_url": f"rtsp://admin:{secret_pass}@10.0.0.50:554/h264/ch1/main",
        "location_description": "Watchtower 4",
    }
    response = await client.post("/api/v1/cameras", json=payload)
    assert response.status_code == 201
    data = response.json()
    
    # Ensure password is not exposed
    assert secret_pass not in response.text
    assert data["rtsp_url"] == "rtsp://admin:****@10.0.0.50:554/h264/ch1/main"

    camera_id = data["id"]
    get_res = await client.get(f"/api/v1/cameras/{camera_id}")
    assert get_res.status_code == 200
    assert secret_pass not in get_res.text
    assert get_res.json()["rtsp_url"] == "rtsp://admin:****@10.0.0.50:554/h264/ch1/main"


@pytest.mark.asyncio
async def test_get_camera_not_found(client: AsyncClient):
    response = await client.get("/api/v1/cameras/cam-nonexistent-999")
    assert response.status_code == 404
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "CAMERA_NOT_FOUND"
    assert "nonexistent" in data["error"]["message"]


@pytest.mark.asyncio
async def test_list_cameras_and_filtering(client: AsyncClient):
    # Create test cameras
    await client.post(
        "/api/v1/cameras",
        json={"name": "Sector North A", "rtsp_url": "rtsp://10.0.0.1:554/live"},
    )
    await client.post(
        "/api/v1/cameras",
        json={"name": "Sector North B", "rtsp_url": "rtsp://10.0.0.2:554/live"},
    )
    await client.post(
        "/api/v1/cameras",
        json={"name": "Sector South C", "rtsp_url": "rtsp://10.0.0.3:554/live"},
    )

    # List all
    res = await client.get("/api/v1/cameras")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3
    assert data["page"] == 1
    assert data["total_pages"] == 1

    # Search filter
    res_search = await client.get("/api/v1/cameras?search=North")
    assert res_search.status_code == 200
    search_data = res_search.json()
    assert search_data["total"] == 2
    assert all("North" in c["name"] for c in search_data["items"])

    # Status filter
    res_status = await client.get("/api/v1/cameras?status=INACTIVE")
    assert res_status.status_code == 200
    assert res_status.json()["total"] == 3


@pytest.mark.asyncio
async def test_update_camera(client: AsyncClient):
    create_res = await client.post(
        "/api/v1/cameras",
        json={"name": "Original Name", "rtsp_url": "rtsp://192.168.1.100:554/stream1"},
    )
    camera_id = create_res.json()["id"]

    update_payload = {
        "name": "Updated Camera Name",
        "location_lat": 28.6139,
        "location_lng": 77.2090,
        "location_description": "Sector 9 Checkpoint",
        "camera_type": "PTZ",
    }
    update_res = await client.patch(f"/api/v1/cameras/{camera_id}", json=update_payload)
    assert update_res.status_code == 200
    data = update_res.json()
    assert data["name"] == "Updated Camera Name"
    assert data["location_lat"] == 28.6139
    assert data["location_lng"] == 77.2090
    assert data["camera_type"] == "PTZ"
    assert data["location_description"] == "Sector 9 Checkpoint"


@pytest.mark.asyncio
async def test_update_nonexistent_camera(client: AsyncClient):
    res = await client.patch(
        "/api/v1/cameras/cam-unknown",
        json={"name": "New Name"},
    )
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "CAMERA_NOT_FOUND"


@pytest.mark.asyncio
async def test_deactivate_camera(client: AsyncClient):
    create_res = await client.post(
        "/api/v1/cameras",
        json={"name": "Active Post 1", "rtsp_url": "rtsp://192.168.1.200:554/stream"},
    )
    camera_id = create_res.json()["id"]

    # Deactivate
    deact_res = await client.post(f"/api/v1/cameras/{camera_id}/deactivate")
    assert deact_res.status_code == 200
    data = deact_res.json()
    assert data["status"] == "DEACTIVATED"
    assert data["active"] is False

    # Deactivating again returns 400
    deact_again = await client.post(f"/api/v1/cameras/{camera_id}/deactivate")
    assert deact_again.status_code == 400
    assert deact_again.json()["error"]["code"] == "CAMERA_ALREADY_DEACTIVATED"


@pytest.mark.asyncio
async def test_delete_camera(client: AsyncClient):
    create_res = await client.post(
        "/api/v1/cameras",
        json={"name": "Temporary Camera", "rtsp_url": "rtsp://192.168.1.50:554/temp"},
    )
    camera_id = create_res.json()["id"]

    # Delete
    del_res = await client.delete(f"/api/v1/cameras/{camera_id}")
    assert del_res.status_code == 204

    # Subsequent GET returns 404
    get_res = await client.get(f"/api/v1/cameras/{camera_id}")
    assert get_res.status_code == 404
    assert get_res.json()["error"]["code"] == "CAMERA_NOT_FOUND"

    # Subsequent DELETE returns 404
    del_again = await client.delete(f"/api/v1/cameras/{camera_id}")
    assert del_again.status_code == 404
