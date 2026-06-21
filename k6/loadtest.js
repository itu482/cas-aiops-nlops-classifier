import http from "k6/http";
import { sleep } from "k6";

export const options = {
  vus: 10,
  duration: "60s",
};

const comments = [
  // Support / Praise
  "Great decision by the government — finally some common sense.",
  "Das ist eine ausgezeichnete Massnahme, volle Unterstützung!",
  // Criticism
  "This policy is a complete disaster and will hurt ordinary people.",
  "Die Regierung hat wieder mal auf ganzer Linie gescheitert.",
  // Question
  "Where is the evidence for this claim?",
  "Welche Studien belegen das eigentlich?",
  // Information
  "The report actually says the opposite on page 12.",
  "Laut Bundesamt für Statistik stiegen die Zahlen um 3 Prozent.",
  // Humor / Sarcasm
  "Sure, because politicians never lie. 😂",
  "Ja aber sicher haha",
];

export default function () {
  const comment = comments[Math.floor(Math.random() * comments.length)];

  http.post(
    `${__ENV.BASE_URL}/classify`,
    JSON.stringify({ comment }),
    { headers: { "Content-Type": "application/json" } }
  );

  sleep(0.1);
}
