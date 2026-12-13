import { Check, Headphones, MapPin, Pause, Volume2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import "./qr_basic_info_screen.css";

function getSections(qrBasicInfo) {
  if (!qrBasicInfo || typeof qrBasicInfo !== "object") return [];
  if (Array.isArray(qrBasicInfo.sections)) return qrBasicInfo.sections;

  return Object.entries(qrBasicInfo)
    .filter(([key]) => key !== "title")
    .map(([heading, text]) => ({ heading, text: String(text ?? "") }));
}

export default function QrBasicInfoScreen({
  item,
  mapNode,
  currentLocation,
  onUseAsCurrentLocation,
}) {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const sections = useMemo(() => getSections(item?.qr_basic_info), [item]);

  const isEligibleLocation = mapNode?.can_be_current_location === true;
  const isCurrentLocation = Boolean(
    mapNode?.node_key && mapNode.node_key === currentLocation?.node_key,
  );

  useEffect(() => {
    setImageFailed(false);
    return () => window.speechSynthesis?.cancel();
  }, [item?.item_id]);

  function toggleListen() {
    if (!("speechSynthesis" in window)) return;

    if (isSpeaking) {
      window.speechSynthesis.cancel();
      setIsSpeaking(false);
      return;
    }

    const spokenText = [
      item?.qr_basic_info?.title || item?.name,
      ...sections.flatMap((section) => [section.heading, section.text]),
    ]
      .filter(Boolean)
      .join(". ");

    const utterance = new SpeechSynthesisUtterance(spokenText);
    utterance.lang = "en-US";
    utterance.rate = 0.94;
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);

    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
    setIsSpeaking(true);
  }

  return (
    <article className="qr-info-screen">
      <div className="qr-info-intro">
        <p className="screen-kicker">QR basic information</p>
        <h1>{item?.qr_basic_info?.title || item?.name}</h1>
        <p className="qr-info-meta">
          {[item?.item_type, item?.floor, item?.hall]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </div>

      <div className="qr-item-image-frame">
        <img
          src={
            imageFailed
              ? "/item_images/placeholder.svg"
              : `/item_images/${item.item_id}.webp`
          }
          alt={item.name}
          onError={() => setImageFailed(true)}
        />
      </div>

      <div className="qr-info-toolbar">
        <button
          type="button"
          className={`listen-button ${isSpeaking ? "is-speaking" : ""}`}
          onClick={toggleListen}
        >
          {isSpeaking ? <Pause aria-hidden="true" /> : <Volume2 aria-hidden="true" />}
          {isSpeaking ? "Stop listening" : "Listen"}
        </button>

        <span className="qr-info-source">
          <Headphones aria-hidden="true" />
          Museum QR guide
        </span>
      </div>

      <div className="qr-info-sections">
        {sections.map((section, index) => (
          <section key={`${section.heading}-${index}`} className="qr-info-section">
            <span>{String(index + 1).padStart(2, "0")}</span>
            <div>
              <h2>{section.heading}</h2>
              <p>{section.text}</p>
            </div>
          </section>
        ))}
      </div>

      {isEligibleLocation && (
        <aside className="use-location-card">
          <MapPin aria-hidden="true" />
          <div>
            <strong>
              {isCurrentLocation
                ? "This is your current location"
                : "Are you standing here?"}
            </strong>
            <span>
              {isCurrentLocation
                ? "The map and future directions will start from this item."
                : "Set this item as your location to enable the map pin and directions."}
            </span>
          </div>
          <button
            type="button"
            disabled={isCurrentLocation}
            onClick={() => onUseAsCurrentLocation(mapNode)}
          >
            {isCurrentLocation ? <Check aria-hidden="true" /> : <MapPin aria-hidden="true" />}
            {isCurrentLocation ? "Location Set" : "Use as Location"}
          </button>
        </aside>
      )}
    </article>
  );
}
