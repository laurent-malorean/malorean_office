// Les dates de l'appareil, aux formats du wiki (celui du serveur : « AAAA-MM-JJ », « AAAA-MM-JJ HH:MM »).

const two = (n) => String(n).padStart(2, "0");

// Le jour, au format 2026-10-26.
export const today = (now = new Date()) => `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;

// Le jour et l'heure, au format 2026-10-26 09:05.
export const dateTime = (now = new Date()) => `${today(now)} ${two(now.getHours())}:${two(now.getMinutes())}`;

// Le mois, au format 2026-10.
export const month = (now = new Date()) => `${now.getFullYear()}-${two(now.getMonth() + 1)}`;
