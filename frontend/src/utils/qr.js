const ITEM_ID_PATTERN = /^[a-z0-9]+(?:_[a-z0-9]+)*$/;

/**
 * Accepts the final QR URL contract, a relative URL, JSON, or a raw item_id.
 * Final printed QR example: https://example.com/visit?item=ramesses_ii
 */
export function parseItemIdFromQr(rawValue) {
  const value = String(rawValue ?? "").trim();

  if (!value) {
    throw new Error("The QR code is empty.");
  }

  if (ITEM_ID_PATTERN.test(value)) {
    return value;
  }

  try {
    const parsedJson = JSON.parse(value);
    const jsonItemId = String(parsedJson?.item_id ?? parsedJson?.item ?? "").trim();
    if (ITEM_ID_PATTERN.test(jsonItemId)) {
      return jsonItemId;
    }
  } catch {
    // It is not JSON. Continue with URL parsing.
  }

  try {
    const url = new URL(value, window.location.origin);
    const itemId = String(url.searchParams.get("item") ?? "").trim();
    if (ITEM_ID_PATTERN.test(itemId)) {
      return itemId;
    }
  } catch {
    // Fall through to the visitor-facing error below.
  }

  throw new Error(
    "This is not a valid GEM item QR. Please scan a QR code that contains an item ID.",
  );
}

export function normalizeItemMapNode(row) {
  if (!row?.node_key) return null;

  return {
    item_id: row.item_id,
    name: row.name,
    node_key: row.node_key,
    label: row.node_label || row.label || row.name,
    node_type: row.node_type,
    floor: row.node_floor || row.floor,
    zone_or_hall: row.zone_or_hall,
    x_coord: Number(row.x_coord),
    y_coord: Number(row.y_coord),
    has_qr: Boolean(row.has_qr),
    can_be_current_location: Boolean(row.can_be_current_location),
    can_be_destination: Boolean(row.can_be_destination),
  };
}
