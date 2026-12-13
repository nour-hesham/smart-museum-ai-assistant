import { api } from "../api.js";
import { API_ENDPOINTS } from "../contracts/api_contracts.js";
import { getSessionId } from "./session_service.js";

function toFiniteNumber(value, fieldName) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    throw new Error(`The route contains an invalid ${fieldName}.`);
  }
  return numeric;
}

function normalizeRouteNode(rawNode) {
  if (!rawNode?.node_key) {
    throw new Error("The directions response contains a route node without a key.");
  }

  return {
    node_key: rawNode.node_key,
    label: rawNode.label || rawNode.node_key,
    node_type: rawNode.node_type || null,
    x_coord: toFiniteNumber(rawNode.x_coord, "x coordinate"),
    y_coord: toFiniteNumber(rawNode.y_coord, "y coordinate"),
  };
}

export function normalizeNavigationRoute(rawRoute) {
  const routeNodes = Array.isArray(rawRoute?.route_nodes)
    ? rawRoute.route_nodes.map(normalizeRouteNode)
    : [];

  if (!rawRoute?.from_node_key || !rawRoute?.to_node_key) {
    throw new Error("The directions response is missing its start or destination.");
  }

  if (routeNodes.length === 0) {
    throw new Error("The directions response does not contain map coordinates.");
  }

  return {
    request_id: rawRoute.request_id || null,
    interaction_id: rawRoute.interaction_id ?? null,
    from_item_id: rawRoute.from_item_id || null,
    from_node_key: rawRoute.from_node_key,
    from_label: rawRoute.from_label || routeNodes[0]?.label || "Current location",
    to_node_key: rawRoute.to_node_key,
    to_label: rawRoute.to_label || routeNodes.at(-1)?.label || "Destination",
    instructions_text:
      rawRoute.instructions_text ||
      "Follow the highlighted route on the museum map.",
    total_weight:
      rawRoute.total_weight == null ? null : Number(rawRoute.total_weight),
    path_node_keys: Array.isArray(rawRoute.path_node_keys)
      ? rawRoute.path_node_keys
      : routeNodes.map((node) => node.node_key),
    route_nodes: routeNodes,
    already_here: Boolean(rawRoute.already_here),
  };
}

export async function getNavigationRoute({
  fromItemId,
  toNodeKey,
  requestId = null,
}) {
  if (!fromItemId) {
    throw new Error(
      "Your current location is missing an item identifier. Scan your location again.",
    );
  }

  if (!toNodeKey) {
    throw new Error("The requested destination could not be identified.");
  }

  const response = await api.get(API_ENDPOINTS.directionsByItem, {
    params: {
      from_item_id: fromItemId,
      to_node_key: toNodeKey,
      session_id: getSessionId(),
      request_id: requestId,
    },
    timeout: 20000,
  });

  return normalizeNavigationRoute(response.data);
}

export function createAlreadyHereRoute({ currentLocation, destinationLabel }) {
  if (!currentLocation?.node_key) {
    throw new Error("A valid current location is required to display this route.");
  }

  return normalizeNavigationRoute({
    from_item_id: currentLocation.item_id || null,
    from_node_key: currentLocation.node_key,
    from_label: currentLocation.label || "Current location",
    to_node_key: currentLocation.node_key,
    to_label: destinationLabel || currentLocation.label || "Destination",
    instructions_text:
      "You are already at this destination. Look for the exhibit or hall around your current position.",
    total_weight: 0,
    path_node_keys: [currentLocation.node_key],
    route_nodes: [currentLocation],
    already_here: true,
  });
}
