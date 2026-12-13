import {
  BookOpenText,
  CircleSlash2,
  Headphones,
  Pause,
  ShieldCheck,
  Sparkles,
  Volume2,
} from "lucide-react";
import { useEffect, useState } from "react";
import "./rag_info_screen.css";

export default function RagInfoScreen({ result }) {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const item = result?.item;
  const isGrounded = result?.grounded === true;
  const AnswerIcon = isGrounded ? ShieldCheck : CircleSlash2;

  useEffect(() => {
    setImageFailed(false);
    setIsSpeaking(false);
    window.speechSynthesis?.cancel();

    return () => window.speechSynthesis?.cancel();
  }, [item?.item_id, result?.answer]);

  function toggleListen() {
    if (!("speechSynthesis" in window)) return;

    if (isSpeaking) {
      window.speechSynthesis.cancel();
      setIsSpeaking(false);
      return;
    }

    const utterance = new SpeechSynthesisUtterance(
      `${item?.name || "Museum item"}. ${result?.answer || ""}`,
    );
    utterance.lang = "en-US";
    utterance.rate = 0.94;
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);

    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
    setIsSpeaking(true);
  }

  return (
    <article className="rag-info-screen">
      <header className="rag-info-heading">
        <p className="screen-kicker">Museum assistant answer</p>
        <h1>{item?.name}</h1>
        <p>
          {[item?.item_type, item?.floor, item?.hall]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </header>

      {result?.is_mock && (
        <div className="rag-prototype-badge">
          <Sparkles aria-hidden="true" />
          Prototype generation until the controlled RAG backend is connected
        </div>
      )}

      <div className="rag-item-image">
        <img
          src={
            imageFailed
              ? "/item_images/placeholder.svg"
              : `/item_images/${item?.item_id}.webp`
          }
          alt={item?.name || "Museum item"}
          onError={() => setImageFailed(true)}
        />
      </div>

      <section className="rag-question-card" aria-label="Visitor question">
        <BookOpenText aria-hidden="true" />
        <div>
          <span>Your question</span>
          <blockquote>“{result?.question}”</blockquote>
        </div>
      </section>

      <section
        className={`rag-answer-card ${isGrounded ? "is-grounded" : "is-unavailable"}`}
        aria-label="Museum assistant answer"
      >
        <div className="rag-answer-label">
          <AnswerIcon aria-hidden="true" />
          {isGrounded ? "Grounded answer" : "Detail unavailable"}
        </div>
        <p>{result?.answer}</p>
      </section>

      <div className="rag-answer-toolbar">
        <button
          type="button"
          className={`listen-button ${isSpeaking ? "is-speaking" : ""}`}
          onClick={toggleListen}
        >
          {isSpeaking ? <Pause aria-hidden="true" /> : <Volume2 aria-hidden="true" />}
          {isSpeaking ? "Stop listening" : "Listen"}
        </button>

        <span>
          <Headphones aria-hidden="true" />
          {result?.source_label}
        </span>
      </div>
    </article>
  );
}
