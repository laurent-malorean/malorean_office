// Dictée : où et comment le texte dicté s'insère dans un champ, sans écran (testé sans navigateur).

const NO_SPACE_BEFORE_TEXT = /^[,.;:!?)\]}»…]/; // le texte dicté se colle au mot précédent
const NO_SPACE_AFTER_CARET = /[\s(\[{«'’‘"“]$/; // rien à ajouter après un espace, une parenthèse, un guillemet ouvrant
const NO_SPACE_BEFORE_NEXT = /^[\s,.;:!?)\]}»…'’]/; // le texte qui suit n'a pas besoin d'espace
const STARTS_A_SENTENCE = /[.!?…\n«“]$/;

// Le texte dicté remplace la sélection [start, end] de value ; rend le nouveau contenu et la place du curseur, à la fin
// du texte inséré. Une espace est ajoutée de chaque côté seulement si besoin, et le texte prend une majuscule dans un
// champ vide, après une fin de phrase ou un retour à la ligne.
export function insertDictated(value, start, end, text) {
  const dictated = text.trim();
  if (!dictated) return { value, caret: start };
  const before = value.slice(0, start);
  const after = value.slice(end);
  const trimmed = before.replace(/[ \t]+$/, "");
  const sentenceStart = trimmed === "" ? after.trim() === "" : STARTS_A_SENTENCE.test(trimmed);
  const inserted = sentenceStart ? dictated[0].toLocaleUpperCase("fr") + dictated.slice(1) : dictated;
  const spaceBefore = before !== "" && !NO_SPACE_AFTER_CARET.test(before) && !NO_SPACE_BEFORE_TEXT.test(dictated) ? " " : "";
  const spaceAfter = after !== "" && !NO_SPACE_BEFORE_NEXT.test(after) ? " " : "";
  return {
    value: before + spaceBefore + inserted + spaceAfter + after,
    caret: before.length + spaceBefore.length + inserted.length + spaceAfter.length,
  };
}
