// Liens dans un commentaire d'une action du CRM : les adresses internet deviennent cliquables, le reste reste tel
// qu'écrit (testé sans navigateur). Seules http et https sont reconnues, jamais javascript: ou autre.

// [texte](adresse), <adresse>, ou une adresse seule.
const LINK = /\[([^\]\n]+)\]\((https?:\/\/[^\s()]+(?:\([^\s()]*\)[^\s()]*)*)\)|<(https?:\/\/[^\s<>]+)>|(https?:\/\/[^\s<>]+)/gi;

// Une adresse seule ne garde pas la ponctuation qui la suit, ni une parenthèse fermante qu'elle n'a pas ouverte.
function trimBare(url) {
  let end = url.length;
  for (;;) {
    const last = url[end - 1];
    const unbalanced = last === ")" && (url.slice(0, end).match(/\(/g) ?? []).length < (url.slice(0, end).match(/\)/g) ?? []).length;
    if (!/[.,;:!?'"»]/.test(last) && !unbalanced) return url.slice(0, end);
    end -= 1;
  }
}

// Les parties d'un commentaire, dans l'ordre : { text } pour du texte, { text, href } pour un lien.
export function commentParts(comment) {
  const parts = [];
  const push = (part) => part.text && parts.push(part);
  let at = 0;
  for (const match of comment.matchAll(LINK)) {
    const [whole, label, labelled, bracketed, bare] = match;
    const url = bare ? trimBare(bare) : null;
    if (bare && !/^https?:\/\/./i.test(url)) continue;
    push({ text: comment.slice(at, match.index) });
    push(label ? { text: label, href: labelled } : { text: bracketed ?? url, href: bracketed ?? url });
    at = match.index + (bare ? url.length : whole.length);
  }
  push({ text: comment.slice(at) });
  return parts;
}
