import "./museum_map.css";

const MAP_WIDTH = 1664;
const MAP_HEIGHT = 2344;

function Marker({ node, type }) {
  if (!node) return null;

  const isStart = type === "start";

  return (
    <g
      filter="url(#pin-shadow)"
      className="route-pin-group"
      aria-label={isStart ? "Current location" : "Destination"}
    >
      <circle
        cx={node.x_coord}
        cy={node.y_coord}
        r="38"
        className={isStart ? "start-pin-pulse" : "end-pin-pulse"}
      />
      <circle
        cx={node.x_coord}
        cy={node.y_coord}
        r="25"
        className={isStart ? "start-pin" : "end-pin"}
      />
      <text
        x={node.x_coord}
        y={node.y_coord + 10}
        textAnchor="middle"
        className="pin-symbol"
      >
        {isStart ? "●" : "★"}
      </text>
      <text
        x={node.x_coord}
        y={node.y_coord - 55}
        textAnchor="middle"
        className="pin-label"
      >
        {isStart ? "You are here" : "Destination"}
      </text>
    </g>
  );
}

/**
 * Reusable map renderer extracted from the verified route tester.
 *
 * Important: this component preserves the working coordinate system and SVG
 * fixes from the navigation prototype. Do not replace it with the old
 * generated MapScreen placeholder.
 */
export default function MuseumMap({
  nodes = [],
  route = null,
  currentNode = null,
  showDestinationDots = false,
  className = "",
  compact = false,
}) {
  const routeNodes = route?.route_nodes ?? [];
  const routePoints = routeNodes.length > 1
    ? routeNodes.map((node) => `${node.x_coord},${node.y_coord}`).join(" ")
    : "";

  const routeStart = routeNodes[0] ?? currentNode;
  const routeEnd = routeNodes.at(-1) ?? null;
  const destinationOverlapsStart = Boolean(
    routeStart?.node_key && routeEnd?.node_key === routeStart.node_key,
  );

  return (
    <div
      className={`museum-map-frame ${
        compact ? "museum-map-frame--compact" : ""
      } ${className}`.trim()}
    >
      <svg
        className="museum-map-svg"
        viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label="Grand Egyptian Museum map"
      >
        <defs>
          <marker
            id="route-arrow"
            markerWidth="18"
            markerHeight="18"
            refX="9"
            refY="5"
            orient="auto"
            markerUnits="userSpaceOnUse"
            viewBox="0 0 10 10"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" className="route-arrow-head" />
          </marker>

          <filter id="pin-shadow" x="-50%" y="-50%" width="200%" height="200%">
            <feDropShadow dx="0" dy="8" stdDeviation="8" floodOpacity="0.35" />
          </filter>
        </defs>

        <image
          href="/map.png"
          x="0"
          y="0"
          width={MAP_WIDTH}
          height={MAP_HEIGHT}
        />

        {showDestinationDots &&
          nodes
            .filter(
              (node) =>
                node.can_be_destination === true && node.node_type !== "junction",
            )
            .map((node) => (
              <circle
                key={node.node_key}
                cx={node.x_coord}
                cy={node.y_coord}
                r="10"
                className="destination-dot"
              />
            ))}

        {routePoints && (
          <>
            <polyline
              points={routePoints}
              className="route-line-outline"
              fill="none"
            />
            <polyline
              points={routePoints}
              className="route-line"
              fill="none"
              markerEnd="url(#route-arrow)"
            />
          </>
        )}

        <Marker node={routeStart} type="start" />
        {!destinationOverlapsStart && <Marker node={routeEnd} type="end" />}
      </svg>
    </div>
  );
}
