import { useEffect, useState } from "react";
import { useLocation, useParams } from "react-router-dom";
import { api } from "../api";
import type { CefrCertificate } from "../types";

const SKILL_RU: Record<string, string> = {
  vocab: "Слова",
  grammar: "Грамматика",
  listening: "На слух",
  speaking: "Разговор",
};

export function CertVerifyScreen() {
  const params = useParams();
  const location = useLocation();
  const code = params.code || location.pathname.replace(/^\/cert\//, "").split("/")[0] || "";
  const [paper, setPaper] = useState<CefrCertificate | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!code) {
      setError("Грамота не найдена");
      return;
    }
    api<CefrCertificate>(`/api/certificates/${encodeURIComponent(code)}`)
      .then(setPaper)
      .catch((reason: Error) => setError(reason.message || "Грамота не найдена"));
  }, [code]);

  return (
    <div className="cert-verify">
      <div className="cert-gold">
        <div className="cert-kicker">YAPPO · ENGLISH LEVEL</div>
        {error && <h1>Грамота не найдена</h1>}
        {paper && (
          <>
            <h1>{paper.title || `Уровень ${paper.level}`}</h1>
            <p className="cert-name">{paper.name}</p>
            <p>Код {paper.code}</p>
            <p>Выдана {paper.issued_at}</p>
            <ul>
              {Object.entries(paper.scores || {}).map(([skill, score]) => (
                <li key={skill}>{SKILL_RU[skill] || skill}: {score}</li>
              ))}
            </ul>
            <p className="cert-ok">Подлинная грамота Yappo</p>
          </>
        )}
        {!paper && !error && <p>Проверяем грамоту…</p>}
      </div>
    </div>
  );
}
