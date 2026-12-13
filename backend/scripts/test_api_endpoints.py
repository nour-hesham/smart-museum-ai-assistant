import requests

BASE_URL = "http://127.0.0.1:8000"


TEST_ENDPOINTS = [
    {
        "name": "Health Check",
        "url": f"{BASE_URL}/api/health",
    },
    {
        "name": "Get Ramesses II item",
        "url": f"{BASE_URL}/api/items/ramesses_ii",
    },
    {
        "name": "Get Ramesses II map node",
        "url": f"{BASE_URL}/api/items/ramesses_ii/map-node",
    },
    {
        "name": "Get all map nodes",
        "url": f"{BASE_URL}/api/map/nodes",
    },
    {
        "name": "Get QR nodes",
        "url": f"{BASE_URL}/api/map/qr-nodes",
    },
    {
        "name": "Get destination nodes",
        "url": f"{BASE_URL}/api/map/destinations",
    },
    {
        "name": "Directions node to node",
        "url": (
            f"{BASE_URL}/api/directions"
            "?from_node_key=node_king_khufus_boat"
            "&to_node_key=node_gift_shop"
        ),
    },
    {
        "name": "Directions by item",
        "url": (
            f"{BASE_URL}/api/directions/by-item"
            "?from_item_id=king_khufus_boat"
            "&to_node_key=node_gift_shop"
        ),
    },
]


def test_endpoint(name, url):
    print("=" * 80)
    print(f"Testing: {name}")
    print(f"URL: {url}")

    try:
        response = requests.get(url, timeout=10)

        print("Status code:", response.status_code)

        if response.status_code != 200:
            print("FAILED")
            print(response.text)
            return False

        data = response.json()

        if isinstance(data, dict):
            print("Response keys:", list(data.keys()))

            if "items" in data:
                print("Items count:", len(data["items"]))

            if "nodes" in data:
                print("Nodes count:", len(data["nodes"]))

            if "destinations" in data:
                print("Destinations count:", len(data["destinations"]))

            if "route_nodes" in data:
                print("Route nodes count:", len(data["route_nodes"]))
                print("Instructions:", data.get("instructions_text"))

        print("PASSED")
        return True

    except Exception as e:
        print("ERROR")
        print(e)
        return False


def main():
    passed = 0
    failed = 0

    for endpoint in TEST_ENDPOINTS:
        ok = test_endpoint(endpoint["name"], endpoint["url"])

        if ok:
            passed += 1
        else:
            failed += 1

    print("=" * 80)
    print("API TEST SUMMARY")
    print("Passed:", passed)
    print("Failed:", failed)

    if failed == 0:
        print("All backend API tests passed.")
    else:
        print("Some API tests failed. Fix them before frontend.")


if __name__ == "__main__":
    main()
