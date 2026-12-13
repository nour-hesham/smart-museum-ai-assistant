import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import MuseumMap from "../components/map/museum_map.jsx";
import "./route_tester_page.css";

export default function RouteTesterPage() {
  const [nodes, setNodes] = useState([]);
  const [fromItemId, setFromItemId] = useState("");
  const [toNodeKey, setToNodeKey] = useState("");
  const [route, setRoute] = useState(null);
  const [loadingNodes, setLoadingNodes] = useState(true);
  const [loadingRoute, setLoadingRoute] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadNodes() {
      setLoadingNodes(true);
      setError("");

      try {
        const response = await api.get("/api/map/nodes");
        const loadedNodes = response.data?.nodes ?? [];
        setNodes(loadedNodes);

        const firstStart = loadedNodes.find(
          (node) => node.can_be_current_location === true && node.item_id,
        );
        const firstDestination = loadedNodes.find(
          (node) =>
            node.can_be_destination === true &&
            node.node_key !== firstStart?.node_key,
        );

        if (firstStart) setFromItemId(firstStart.item_id);
        if (firstDestination) setToNodeKey(firstDestination.node_key);
      } catch (requestError) {
        console.error(requestError);
        setError(
          "Could not load map nodes. Make sure the backend is running on http://127.0.0.1:8000.",
        );
      } finally {
        setLoadingNodes(false);
      }
    }

    loadNodes();
  }, []);

  const startNodes = useMemo(
    () =>
      nodes
        .filter(
          (node) => node.can_be_current_location === true && Boolean(node.item_id),
        )
        .sort((a, b) => (a.label ?? "").localeCompare(b.label ?? "")),
    [nodes],
  );

  const destinationNodes = useMemo(
    () =>
      nodes
        .filter((node) => node.can_be_destination === true)
        .sort((a, b) => (a.label ?? "").localeCompare(b.label ?? "")),
    [nodes],
  );

  async function loadSelectedRoute(event) {
    event.preventDefault();

    if (!fromItemId || !toNodeKey) {
      setError("Choose both a starting location and a destination.");
      return;
    }

    setLoadingRoute(true);
    setError("");
    setRoute(null);

    try {
      const response = await api.get("/api/directions/by-item", {
        params: { from_item_id: fromItemId, to_node_key: toNodeKey },
      });
      setRoute(response.data);
    } catch (requestError) {
      console.error(requestError);
      setError(
        requestError.response?.data?.detail ||
          "Could not load this route. Check the backend terminal for the exact error.",
      );
    } finally {
      setLoadingRoute(false);
    }
  }

  return (
    <div className="route-tester-page">
      <header className="route-tester-header">
        <div>
          <span className="route-tester-eyebrow">Developer tool</span>
          <h1>Navigation Route Tester</h1>
          <p>The verified route tester is preserved separately from the visitor app.</p>
        </div>
        <a className="route-tester-back" href="/">
          Open visitor app
        </a>
      </header>

      <section className="route-tester-panel">
        <form className="route-form" onSubmit={loadSelectedRoute}>
          <label>
            <span>Starting location</span>
            <select
              value={fromItemId}
              onChange={(event) => setFromItemId(event.target.value)}
              disabled={loadingNodes || loadingRoute}
            >
              <option value="">Choose a start</option>
              {startNodes.map((node) => (
                <option key={node.node_key} value={node.item_id}>
                  {node.label}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Destination</span>
            <select
              value={toNodeKey}
              onChange={(event) => setToNodeKey(event.target.value)}
              disabled={loadingNodes || loadingRoute}
            >
              <option value="">Choose a destination</option>
              {destinationNodes.map((node) => (
                <option key={node.node_key} value={node.node_key}>
                  {node.label}
                </option>
              ))}
            </select>
          </label>

          <button
            type="submit"
            disabled={loadingNodes || loadingRoute || !fromItemId || !toNodeKey}
          >
            {loadingRoute ? "Loading route..." : "Show Route"}
          </button>
        </form>

        <div className="route-test-summary">
          <span>Starts: {startNodes.length}</span>
          <span>Destinations: {destinationNodes.length}</span>
          <span>Loaded nodes: {nodes.length}</span>
        </div>
      </section>

      {error && <div className="route-tester-error">{error}</div>}

      {route && (
        <section className="route-card">
          <h2>
            {route.from_label} → {route.to_label}
          </h2>
          <p>{route.instructions_text}</p>
          <div className="route-meta">
            <span>
              <strong>Weight:</strong> {route.total_weight}
            </span>
            <span>
              <strong>Route nodes:</strong> {route.route_nodes?.length ?? 0}
            </span>
          </div>
          <details className="route-debug">
            <summary>Show route node sequence</summary>
            <ol>
              {route.route_nodes?.map((node) => (
                <li key={node.node_key}>
                  <code>{node.node_key}</code> — {node.label} ({node.x_coord},{" "}
                  {node.y_coord})
                </li>
              ))}
            </ol>
          </details>
        </section>
      )}

      <main className="route-tester-map-section">
        <MuseumMap nodes={nodes} route={route} showDestinationDots />
      </main>
    </div>
  );
}
